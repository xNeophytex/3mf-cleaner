"""Ordnerüberwachung: bereinigt neue 3MF-Dateien (und ZIPs mit 3MF) in den eingetragenen Ordnern.

Eine einzelne Arbeitsschlange verarbeitet die Dateien nacheinander. Eigene Schreibvorgänge
(bereinigte Datei, Sicherungsordner, Temp-Dateien) werden ignoriert, damit keine Schleifen entstehen.
"""
from __future__ import annotations

import os
import queue
import threading
import time
from pathlib import Path
from typing import Callable, Dict, Optional, Set

from . import config, i18n, journal, paths
from .core import Result, clean_file

try:  # watchdog ist ab Stufe 2 nötig
    from watchdog.events import FileSystemEventHandler
    from watchdog.observers import Observer
except Exception:  # pragma: no cover
    FileSystemEventHandler = object  # type: ignore[assignment,misc]
    Observer = None  # type: ignore[assignment]

STABLE_INTERVAL = 1.0  # Sekunden zwischen den Größenprüfungen
STABLE_TIMEOUT = 120.0
IGNORE_SECONDS = 20.0


def wait_until_stable(path: Path, stop: threading.Event, interval: float = None,
                      timeout: float = STABLE_TIMEOUT) -> bool:
    """Wartet, bis die Datei fertig geschrieben ist (Größe unverändert und lesbar)."""
    interval = STABLE_INTERVAL if interval is None else interval
    last, stable = -1, 0
    end = time.time() + timeout
    while time.time() < end and not stop.is_set():
        try:
            size = path.stat().st_size
        except OSError:
            return False
        if size == last and size > 0:
            stable += 1
            if stable >= 2:
                try:
                    with open(path, "rb"):
                        return True
                except OSError:
                    pass  # noch gesperrt
        else:
            stable, last = 0, size
        stop.wait(interval)
    return False


class _Handler(FileSystemEventHandler):  # type: ignore[misc,valid-type]
    def __init__(self, watcher: "Watcher") -> None:
        super().__init__()
        self.w = watcher

    def on_created(self, event) -> None:
        if not event.is_directory:
            self.w.event(event.src_path)

    def on_moved(self, event) -> None:
        if not event.is_directory:
            self.w.event(event.dest_path)


class Watcher:
    def __init__(self, settings_provider: Callable[[], config.Settings],
                 on_result: Callable[[Result], None]) -> None:
        self._settings = settings_provider
        self._on_result = on_result
        self._q: "queue.Queue[Optional[Path]]" = queue.Queue()
        self._pending: Set[str] = set()
        self._ignore: Dict[str, float] = {}
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._worker: Optional[threading.Thread] = None
        self._observer = None
        self._paused_until = 0.0
        self.error = ""

    # ------------------------------------------------------------ Steuerung
    def start(self) -> None:
        """(Neu-)Start der Überwachung mit den aktuellen Einstellungen."""
        self._ensure_worker()
        self.stop_watching()
        self.error = ""
        if Observer is None:
            self.error = i18n.t("watch.err.no_watchdog")
            return
        s = self._settings()
        obs = Observer()
        count = 0
        for folder in s.watch_folders:
            p = Path(folder)
            if not p.is_dir():
                journal.log(f"[watch] Ordner nicht gefunden, übersprungen: {p}")
                continue
            try:
                obs.schedule(_Handler(self), str(p), recursive=bool(s.watch_subfolders))
                count += 1
            except Exception as e:  # noqa: BLE001
                self.error = i18n.t("watch.err.folder", path=p, err=e)
        if count == 0:
            return
        try:
            obs.start()
            self._observer = obs
            journal.log(f"[watch] Überwachung gestartet ({count} Ordner)")
        except Exception as e:  # noqa: BLE001
            self.error = i18n.t("watch.err.start", err=e)

    def stop_watching(self) -> None:
        obs, self._observer = self._observer, None
        if obs is not None:
            try:
                obs.stop()
                obs.join(timeout=3)
            except Exception:  # noqa: BLE001
                pass

    def shutdown(self) -> None:
        self.stop_watching()
        self._stop.set()
        self._q.put(None)
        if self._worker is not None:
            self._worker.join(timeout=3)

    @property
    def running(self) -> bool:
        return self._observer is not None and self._observer.is_alive()

    # ------------------------------------------------------------ Pause
    def pause(self, seconds: Optional[float]) -> None:
        """seconds=None: bis zum Neustart des Programms."""
        self._paused_until = float("inf") if seconds is None else time.time() + seconds

    def resume(self) -> None:
        self._paused_until = 0.0

    def paused(self) -> bool:
        return time.time() < self._paused_until

    # ------------------------------------------------------------ Dateien
    def event(self, path_str: str) -> None:
        if self.paused():
            return
        p = Path(path_str)
        if self._candidate(p, self._settings()):
            self._enqueue(p)

    def scan_now(self) -> int:
        """Alle vorhandenen Dateien in den überwachten Ordnern prüfen (auch während einer Pause)."""
        s = self._settings()
        self._ensure_worker()
        count = 0
        for folder in s.watch_folders:
            root = Path(folder)
            if not root.is_dir():
                continue
            try:
                it = root.rglob("*") if s.watch_subfolders else root.iterdir()
                for p in it:
                    if p.is_file() and self._candidate(p, s):
                        self._enqueue(p)
                        count += 1
            except OSError:
                continue
        return count

    def enqueue_paths(self, files) -> None:
        self._ensure_worker()
        for f in files:
            self._enqueue(Path(f))

    def _candidate(self, p: Path, s: config.Settings) -> bool:
        name = p.name.lower()
        if name.startswith(".3mfclean-"):
            return False
        if not (name.endswith(".3mf") or (s.detect_zip and name.endswith(".zip"))):
            return False
        try:
            bk = config.backup_dir_of(s).resolve()
            p.resolve().relative_to(bk)
            return False  # liegt im Sicherungsordner
        except (ValueError, OSError):
            return True

    def _enqueue(self, p: Path) -> None:
        key = str(p)
        with self._lock:
            if key in self._pending:
                return
            self._pending.add(key)
        self._q.put(p)

    @staticmethod
    def _key(p: Path) -> str:
        """Schlüssel für die Ignorier-Liste: aufgelöster Pfad.

        Die Ordnerüberwachung meldet Pfade je System unterschiedlich (macOS/FSEvents
        liefert den echten Pfad, z. B. /private/var statt /var). Ohne Auflösung
        würden sich eigene und gemeldete Pfade als Zeichenkette unterscheiden und
        die eigene Änderung nicht wiedererkannt.
        """
        try:
            return os.path.realpath(str(p))
        except OSError:
            return str(p)

    def _ignore_for(self, p: Path) -> None:
        with self._lock:
            self._ignore[self._key(p)] = time.time() + IGNORE_SECONDS

    def ignore(self, p: Path) -> None:
        """Eigene Änderungen (z. B. Rückgängig) für kurze Zeit nicht beachten."""
        self._ignore_for(p)

    def _ignored(self, p: Path) -> bool:
        key = self._key(p)
        with self._lock:
            exp = self._ignore.get(key)
            if exp is None:
                return False
            if time.time() > exp:
                del self._ignore[key]
                return False
            return True

    # ------------------------------------------------------------ Arbeiter
    def _ensure_worker(self) -> None:
        if self._worker is not None and self._worker.is_alive():
            return
        self._stop.clear()
        self._worker = threading.Thread(target=self._loop, name="3mf-cleaner-worker", daemon=True)
        self._worker.start()

    def _loop(self) -> None:
        while not self._stop.is_set():
            try:
                p = self._q.get(timeout=0.5)
            except queue.Empty:
                continue
            if p is None:
                break
            try:
                self._handle(p)
            except Exception as e:  # noqa: BLE001
                journal.log(f"[watch] Unerwarteter Fehler bei {p}: {e}")
            finally:
                with self._lock:
                    self._pending.discard(str(p))

    def _handle(self, p: Path) -> None:
        if self._ignored(p):
            return
        if not wait_until_stable(p, self._stop):
            if not self._stop.is_set() and p.exists():
                journal.log(f"[watch] Datei wurde nicht fertig oder ist gesperrt, übersprungen: {p}")
            return
        if self._ignored(p):
            return
        s = self._settings()
        res = clean_file(p, config.to_options(s, skip_own=s.skip_own_files))
        if res.status == "cleaned":
            self._ignore_for(res.output or p)
            self._ignore_for(p)
        journal.record(res)
        self._on_result(res)
