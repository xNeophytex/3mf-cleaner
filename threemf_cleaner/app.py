"""Anwendung: Fenster, Tray, Ordnerüberwachung und Hintergrundarbeit zusammenführen."""
from __future__ import annotations

import collections
import queue
import socket
import threading
import webbrowser
from pathlib import Path
from tkinter import messagebox
from typing import Callable, List, Optional

import customtkinter as ctk

from . import APP_NAME, autostart, config, i18n, journal, service, shellmenu, undo
from . import updates, __version__
from . import theme as T
from .core import Result, clean_file
from .icon import make_icon_image  # noqa: F401  (auch von den Tests benutzt)
from .watcher import Watcher

LOCK_PORT = 47213  # verhindert, dass das Programm zweimal läuft


class App:
    def __init__(self, start_hidden: bool = False) -> None:
        self.settings = config.load()
        i18n.set_language(self.settings.language)
        T.apply_theme(self.settings.theme)
        self.ui_q: "queue.Queue[Callable[[], None]]" = queue.Queue()
        self.recent: "collections.deque[dict]" = collections.deque(maxlen=6)
        self._load_recent()
        self.watcher = Watcher(lambda: self.settings, self._on_watch_result)
        from .ui import MainWindow

        self.main = MainWindow(self)
        self.settings_win = None
        self.info_win = None
        self.tray = None
        self.start_hidden = start_hidden
        self._quitting = False

    # ------------------------------------------------------------ Start und Ende
    def run(self) -> None:
        if self.settings.watch_enabled:
            self.watcher.start()
        self._build_tray()
        if self.tray is not None:
            try:
                self.tray.run_detached()
            except Exception as e:  # noqa: BLE001
                journal.log(f"[tray] Tray nicht verfügbar: {e}")
                self.tray = None
        if self.start_hidden and self.tray is not None:
            self.main.withdraw()
        self.refresh()
        self.main.after(150, self._poll)
        self.main.after(5000, self._tick)
        if self.settings.check_updates:
            self.main.after(2000, lambda: self.check_updates(interactive=False))
        self.main.mainloop()

    def quit(self) -> None:
        if self._quitting:
            return
        self._quitting = True
        try:
            self.watcher.shutdown()
        except Exception:  # noqa: BLE001
            pass
        if self.tray is not None:
            try:
                self.tray.stop()
            except Exception:  # noqa: BLE001
                pass
        self.main.destroy()

    def on_close(self) -> None:
        if self.tray is not None and self.settings.watch_enabled:
            self.main.withdraw()
        else:
            self.quit()

    def _poll(self) -> None:
        while True:
            try:
                fn = self.ui_q.get_nowait()
            except queue.Empty:
                break
            try:
                fn()
            except Exception as e:  # noqa: BLE001
                journal.log(f"[ui] Fehler: {e}")
        if not self._quitting:
            self.main.after(150, self._poll)

    def _tick(self) -> None:
        if self._quitting:
            return
        try:
            if self.main.winfo_viewable():
                self.refresh()
        except Exception:  # noqa: BLE001
            pass
        self.main.after(5000, self._tick)

    # ------------------------------------------------------------ Anzeige
    def refresh(self) -> None:
        self.main.refresh()

    def status(self):
        s = self.settings
        if not s.watch_enabled:
            return i18n.t("app.status.off"), T.MUT
        if self.watcher.error:
            return self.watcher.error[:38], T.ERR
        if self.watcher.paused():
            return i18n.t("app.status.paused"), T.MUT
        if self.watcher.running:
            n = len([f for f in s.watch_folders if Path(f).is_dir()])
            return i18n.t("app.status.active", n=n), T.OK
        return i18n.t("app.status.no_folder"), T.MUT

    def _add_recent(self, res: Result) -> None:
        name = (res.output or res.source).name
        self.recent.appendleft({"id": res.journal_id, "name": name, "status": res.status})
        self.refresh()

    def remove_recent(self, item: dict) -> None:
        """Einen Eintrag aus "Zuletzt bearbeitet" entfernen (bleibt dauerhaft ausgeblendet)."""
        eid = item.get("id")
        if eid and eid not in self.settings.recent_hidden:
            self.settings.recent_hidden.append(eid)
            del self.settings.recent_hidden[:-500]  # Liste nicht unbegrenzt wachsen lassen
            self._save_settings()
        try:
            self.recent.remove(item)
        except ValueError:
            pass
        self.refresh()

    def clear_recent(self) -> None:
        """Die ganze Liste "Zuletzt bearbeitet" leeren (bleibt dauerhaft leer)."""
        self.settings.recent_cleared = journal.now_text()
        self.settings.recent_hidden = []
        self._save_settings()
        self.recent.clear()
        self.refresh()

    def _notify(self, title: str, text: str) -> None:
        if self.tray is not None and self.settings.notifications:
            try:
                self.tray.notify(text, title)
            except Exception:  # noqa: BLE001
                pass

    # ------------------------------------------------------------ Fenster
    def show_main(self) -> None:
        self.main.deiconify()
        self.main.lift()
        self.main.focus_force()
        self.refresh()

    def _open(self, attr: str, factory) -> None:
        win = getattr(self, attr)
        try:
            if win is not None and win.winfo_exists():
                win.deiconify()
                win.lift()
                win.focus_force()
                return
        except Exception:  # noqa: BLE001
            pass
        setattr(self, attr, factory(self))

    def open_settings(self) -> None:
        from .ui import SettingsWindow

        self._open("settings_win", SettingsWindow)

    def open_info(self) -> None:
        from .ui import InfoWindow

        self._open("info_win", InfoWindow)

    # ------------------------------------------------------------ Updates
    def check_updates(self, interactive: bool = False) -> None:
        """Im Hintergrund nach einer neuen Version suchen (nie im Anzeige-Thread)."""
        def work() -> None:
            try:
                newer, err = updates.check(__version__), False
            except Exception:  # noqa: BLE001 - Netz-/API-Fehler sind hier normal
                newer, err = None, True
            self.ui_q.put(lambda: self._update_result(newer, err, interactive))

        threading.Thread(target=work, name="3mf-cleaner-update", daemon=True).start()

    def _update_result(self, newer: Optional[str], error: bool, interactive: bool) -> None:
        if newer:
            if messagebox.askyesno(APP_NAME, i18n.t("ui.update.available", ver=newer, cur=__version__),
                                   parent=self.main):
                webbrowser.open(updates.RELEASES_URL)
        elif interactive:
            key = "ui.update.error" if error else "ui.update.none"
            messagebox.showinfo(APP_NAME, i18n.t(key, cur=__version__), parent=self.main)

    # ------------------------------------------------------------ Einstellungen
    def _save_settings(self) -> None:
        try:
            config.save(self.settings)
        except OSError as e:
            messagebox.showerror(APP_NAME, i18n.t("app.err.settings_save", err=e))

    def save_layout(self) -> None:
        """Kachelgroessen nach dem Ziehen eines Trenners merken."""
        self._save_settings()

    def apply_settings(self, s: config.Settings, autostart_on: bool, menu_on: Optional[bool] = None) -> None:
        self.settings = s
        i18n.set_language(s.language)
        self._save_settings()
        if autostart.supported():
            try:
                autostart.set_enabled(autostart_on)
            except OSError as e:
                messagebox.showwarning(APP_NAME, i18n.t("app.err.autostart", err=e))
        if menu_on is not None and shellmenu.supported():
            try:
                if menu_on:
                    shellmenu.install(with_slicer=bool(s.slicer_path))
                else:
                    shellmenu.uninstall()
            except OSError as e:
                messagebox.showwarning(APP_NAME, i18n.t("app.err.menu", err=e))
        T.apply_theme(s.theme)
        self._apply_watch()
        self.refresh()

    def _apply_watch(self) -> None:
        if self.settings.watch_enabled:
            self.watcher.start()
        else:
            self.watcher.stop_watching()
            self.watcher.error = ""

    def toggle_watch(self) -> None:
        on = bool(self.main.watch_var.get())
        if on and not [f for f in self.settings.watch_folders if Path(f).is_dir()]:
            messagebox.showinfo(APP_NAME, i18n.t("app.info.no_folder_first"), parent=self.main)
            self.main.watch_var.set(False)
            self.open_settings()
            return
        self.settings.watch_enabled = on
        self._save_settings()
        self._apply_watch()
        self.refresh()

    def toggle_watch_from_tray(self) -> None:
        self.main.watch_var.set(not self.settings.watch_enabled)
        self.toggle_watch()

    def toggle_theme(self) -> None:
        self.settings.theme = "light" if ctk.get_appearance_mode() == "Dark" else "dark"
        T.apply_theme(self.settings.theme)
        self._save_settings()
        self.refresh()

    # ------------------------------------------------------------ Arbeit
    def process_paths(self, paths_: List[str]) -> None:
        files = service.expand_paths(paths_, self.settings.detect_zip)
        if not files:
            messagebox.showinfo(APP_NAME, i18n.t("app.info.no_files"), parent=self.main)
            return
        opts = config.to_options(self.settings, skip_own=False)

        def work() -> None:
            results: List[Result] = []
            for p in files:
                res = clean_file(p, opts)
                journal.record(res)
                results.append(res)
                self.ui_q.put(lambda r=res: self._add_recent(r))
            self.ui_q.put(lambda: self._summary(results))

        threading.Thread(target=work, name="3mf-cleaner-manual", daemon=True).start()

    def _summary(self, results: List[Result]) -> None:
        n = {k: sum(1 for r in results if r.status == k) for k in ("cleaned", "skipped", "error")}
        lines = [i18n.t("app.summary.counts", cleaned=n["cleaned"], skipped=n["skipped"], errors=n["error"])]
        for r in results:
            if r.status != "cleaned":
                lines.append(f"• {r.source.name}: {r.message}")
            for note in r.notes:
                lines.append(f"• {r.source.name}: {note}")
        if n["cleaned"]:
            lines.append(i18n.t("app.summary.backups", path=config.backup_dir_of(self.settings)))
        text = "\n".join(lines[:14] + (["…"] if len(lines) > 14 else []))
        show = messagebox.showwarning if n["error"] else messagebox.showinfo
        show(APP_NAME, text, parent=self.main)

    def _on_watch_result(self, res: Result) -> None:  # läuft im Arbeits-Thread
        self.ui_q.put(lambda: self._watch_result_ui(res))

    def _watch_result_ui(self, res: Result) -> None:
        self._add_recent(res)
        if res.status == "cleaned":
            self._notify(i18n.t("app.notify.cleaned"), f"{res.source.name}: {res.message}")
        elif res.status == "error":
            self._notify(i18n.t("app.notify.error"), f"{res.source.name}: {res.message}")

    def scan_now(self) -> None:
        n = self.watcher.scan_now()
        text = i18n.t("app.scan.found", n=n) if n else i18n.t("app.scan.none")
        if self.tray is not None and self.settings.notifications and not self.main.winfo_viewable():
            self._notify(i18n.t("app.notify.scan"), text)
        else:
            messagebox.showinfo(APP_NAME, text, parent=self.main)

    def undo_last(self) -> None:
        entry = undo.undoable()
        if not entry:
            messagebox.showinfo(APP_NAME, i18n.t("app.undo.none"), parent=self.main)
            return
        name = Path(entry.get("output") or entry["source"]).name
        if not messagebox.askyesno(APP_NAME, i18n.t("app.undo.ask", name=name), parent=self.main):
            return
        for key in ("source", "output"):
            if entry.get(key):
                self.watcher.ignore(Path(entry[key]))  # sonst würde die Überwachung sofort wieder bereinigen
        ok, msg = undo.undo(entry)
        (messagebox.showinfo if ok else messagebox.showwarning)(APP_NAME, msg, parent=self.main)

    def _load_recent(self) -> None:
        """Letzte Einträge aus dem Protokoll, ohne die ausgeblendeten (siehe Löschfunktion)."""
        hidden = set(self.settings.recent_hidden)
        cleared = self.settings.recent_cleared
        picked = []
        for e in reversed(journal.read_journal()):
            if not e.get("source") or e.get("undo_of"):
                continue
            if cleared and str(e.get("time") or "") <= cleared:
                continue
            if e.get("id") in hidden:
                continue
            picked.append({"id": e.get("id"),
                           "name": Path(e.get("output") or e["source"]).name,
                           "status": "cleaned"})
            if len(picked) >= (self.recent.maxlen or 6):
                break
        self.recent.extend(picked)

    # ------------------------------------------------------------ Tray
    def _build_tray(self) -> None:
        try:
            import pystray

            image = make_icon_image()
        except Exception as e:  # noqa: BLE001
            journal.log(f"[tray] pystray/Pillow nicht verfügbar: {e}")
            return

        if self.tray is None:
            try:
                self.tray = pystray.Icon("3mf-cleaner", image, APP_NAME, _tray_menu(self))
            except Exception as e:  # noqa: BLE001
                journal.log(f"[tray] Tray-Symbol nicht erstellt: {e}")
                self.tray = None
            return
        self._update_tray_menu()

    def _update_tray_menu(self) -> None:
        if self.tray is None:
            return
        try:
            self.tray.menu = _tray_menu(self)
            self.tray.update_menu()
        except Exception:  # noqa: BLE001
            pass

    # ------------------------------------------------------------ Sprache
    def apply_language(self, lang: str) -> None:
        """Sprache sofort übernehmen (ohne zu speichern): Fenster und Tray neu beschriften."""
        i18n.set_language(lang)
        try:
            self.main.retranslate()
        except Exception:  # noqa: BLE001
            pass
        if self.info_win is not None:
            try:
                self.info_win.destroy()
            except Exception:  # noqa: BLE001
                pass
            self.info_win = None
        self._update_tray_menu()


def _tray_menu(app: "App"):
    """Baut das Tray-Menü in der aktuellen Sprache auf (auch für Tests mit einem Platzhalter)."""
    import pystray

    def ui(fn: Callable[[], None]):
        def cb(icon=None, item=None):
            app.ui_q.put(fn)
        return cb

    pause_menu = pystray.Menu(
        pystray.MenuItem(i18n.t("tray.pause.1h"), ui(lambda: (app.watcher.pause(3600), app.refresh()))),
        pystray.MenuItem(i18n.t("tray.pause.restart"), ui(lambda: (app.watcher.pause(None), app.refresh()))),
        pystray.MenuItem(i18n.t("tray.pause.resume"), ui(lambda: (app.watcher.resume(), app.refresh()))),
    )
    return pystray.Menu(
        pystray.MenuItem(i18n.t("tray.open"), ui(app.show_main), default=True),
        pystray.MenuItem(i18n.t("tray.watch"), ui(app.toggle_watch_from_tray),
                         checked=lambda item: app.settings.watch_enabled),
        pystray.MenuItem(i18n.t("tray.pause"), pause_menu),
        pystray.MenuItem(i18n.t("tray.scan"), ui(app.scan_now)),
        pystray.MenuItem(i18n.t("tray.settings"), ui(app.open_settings)),
        pystray.MenuItem(i18n.t("tray.info"), ui(app.open_info)),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem(i18n.t("tray.quit"), ui(app.quit)),
    )


def run_app(start_hidden: bool = False) -> int:
    lock = socket.socket()
    try:
        lock.bind(("127.0.0.1", LOCK_PORT))
    except OSError:
        try:
            import tkinter

            root = tkinter.Tk()
            root.withdraw()
            messagebox.showinfo(APP_NAME, i18n.t("app.already_running"))
            root.destroy()
        except Exception:  # noqa: BLE001
            print(i18n.t("app.already_running_cli"))
        return 0
    try:
        App(start_hidden=start_hidden).run()
    finally:
        lock.close()
    return 0
