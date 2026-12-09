"""Aufruf aus dem Explorer-Menü: mehrere markierte Dateien werden gesammelt und gemeinsam bearbeitet.

Der Explorer startet das Programm einmal pro Datei. Jeder Aufruf legt seine Datei in eine Warteliste
(ein Eintrag je Datei, keine Schreib-Konflikte). Der erste Aufruf wird zum Leiter, sammelt kurz,
bearbeitet alles und zeigt eine einzige Zusammenfassung. Die anderen Aufrufe beenden sich sofort.
"""
from __future__ import annotations

import socket
import subprocess
import time
import uuid
from pathlib import Path
from typing import Callable, List, Optional

from . import APP_NAME, config, i18n, paths, service
from .core import Result

LEADER_PORT = 47214
COLLECT_SECONDS = 1.2
STALE_SECONDS = 300  # liegengebliebene Einträge (z. B. nach einem Absturz) werden verworfen


def queue_dir() -> Path:
    return paths.data_dir() / "menu-queue"


def _add(files: List[str]) -> None:
    d = queue_dir()
    d.mkdir(parents=True, exist_ok=True)
    for f in files:
        (d / f"{time.time_ns()}-{uuid.uuid4().hex[:8]}.txt").write_text(str(f), encoding="utf-8")


def _take() -> List[str]:
    out: List[str] = []
    try:
        items = sorted(queue_dir().glob("*.txt"))
    except OSError:
        return out
    now = time.time()
    for p in items:
        try:
            age = now - p.stat().st_mtime
            text = p.read_text(encoding="utf-8")
            p.unlink()
        except OSError:
            continue
        if text and age < STALE_SECONDS:
            out.append(text)
    return out


def _become_leader() -> Optional[socket.socket]:
    s = socket.socket()
    try:
        s.bind(("127.0.0.1", LEADER_PORT))
        return s
    except OSError:
        s.close()
        return None


def _show(text: str, warn: bool) -> None:
    try:
        import tkinter
        from tkinter import messagebox

        root = tkinter.Tk()
        root.withdraw()
        try:
            root.attributes("-topmost", True)
        except Exception:  # noqa: BLE001
            pass
        (messagebox.showwarning if warn else messagebox.showinfo)(APP_NAME, text, parent=root)
        root.destroy()
    except Exception:  # noqa: BLE001
        print(text)


def _summary(results: List[Result], notes: List[str], s: config.Settings) -> str:
    if len(results) == 1:
        r = results[0]
        lines = [f"{r.source.name}: {r.message}"] + list(r.notes)
    else:
        n = {k: sum(1 for r in results if r.status == k) for k in ("cleaned", "skipped", "error")}
        lines = [i18n.t("app.summary.counts", cleaned=n["cleaned"], skipped=n["skipped"], errors=n["error"])]
        for r in results:
            if r.status != "cleaned":
                lines.append(f"• {r.source.name}: {r.message}")
            lines += [f"• {r.source.name}: {x}" for x in r.notes]
    lines += notes
    if any(r.status == "cleaned" for r in results):
        lines.append(i18n.t("app.summary.backups", path=config.backup_dir_of(s)))
    return "\n".join(lines[:14] + (["…"] if len(lines) > 14 else []))


def _open_in_slicer(results: List[Result], s: config.Settings) -> List[str]:
    slicer = Path(s.slicer_path) if s.slicer_path else None
    if slicer is None or not slicer.is_file():
        return [i18n.t("menu.err.no_slicer")]
    notes: List[str] = []
    for r in results:
        out = r.output or r.source
        if r.status == "error" or out.suffix.lower() != ".3mf":
            continue
        try:
            subprocess.Popen([str(slicer), str(out)], close_fds=True)
        except OSError as e:
            notes.append(i18n.t("menu.err.slicer_start", err=e))
            break
    return notes


def run(files, open_after: bool = False, show: Optional[Callable[[str, bool], None]] = None) -> int:
    show = show or _show
    files = [str(f) for f in files]
    if not files:
        return 0
    _add(files)
    lock = _become_leader()
    if lock is None:
        return 0  # ein anderer Aufruf sammelt und bearbeitet
    results: List[Result] = []
    s = config.load()
    i18n.set_language(s.language)
    try:
        time.sleep(COLLECT_SECONDS)
        opts = config.to_options(s, skip_own=False)
        while True:
            batch = _take()
            if not batch:
                break
            results += service.process(batch, opts)
    finally:
        lock.close()
    late = _take()  # Nachzügler, die kurz vor dem Freigeben dazukamen
    if late:
        results += service.process(late, config.to_options(s, skip_own=False))
    notes = _open_in_slicer(results, s) if open_after else []
    failed = any(r.status == "error" for r in results)
    show(_summary(results, notes, s), failed)
    return 1 if failed else 0
