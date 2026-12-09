"""Fenster: Hauptfenster, Einstellungen und Info (customtkinter, nach dem Design-Entwurf)."""
from __future__ import annotations

import dataclasses
import os
import subprocess
import sys
import tkinter as tk
import webbrowser
from tkinter import filedialog, messagebox
from typing import Callable, List

import customtkinter as ctk

from . import APP_NAME, AUTHOR, LICENSE_NAME, PROJECT_URL, __version__
from . import autostart, config, i18n, journal, paths, shellmenu, symbols
from . import theme as T

try:  # optional: Dateien ins Fenster ziehen
    from tkinterdnd2 import DND_FILES, TkinterDnD

    class _Base(ctk.CTk, TkinterDnD.DnDWrapper):  # type: ignore[misc,valid-type]
        def __init__(self, *args, **kwargs) -> None:
            super().__init__(*args, **kwargs)
            try:
                self.TkdndVersion = TkinterDnD._require(self)
                self.dnd_ok = True
            except Exception:  # noqa: BLE001
                self.dnd_ok = False
except Exception:  # noqa: BLE001
    DND_FILES = None

    class _Base(ctk.CTk):  # type: ignore[no-redef]
        dnd_ok = False

THEME_CODES = ("dark", "light", "system")


def _lang_label(code: str) -> str:
    return i18n.t(f"ui.set.lang.{code}")


def _lang_code(label: str) -> str:
    for code in i18n.LANGUAGES:
        if _lang_label(code) == label:
            return code
    return i18n.DEFAULT


def _theme_label(code: str) -> str:
    return i18n.t(f"ui.set.theme.{code}")


def _theme_code(label: str) -> str:
    for code in THEME_CODES:
        if _theme_label(code) == label:
            return code
    return "dark"


# ---------------------------------------------------------------- Bausteine
def shorten(text: str, n: int = 40) -> str:
    return text if len(text) <= n else "…" + text[-(n - 1):]


class ToolTip:
    """Zeigt nach kurzem Verweilen einen Hinweis über einem Widget (z. B. volle Dateinamen)."""

    def __init__(self, widget, text: str, delay: int = 450) -> None:
        self.widget = widget
        self.text = text
        self.delay = delay
        self._after = None
        self._tip = None
        widget.bind("<Enter>", self._schedule, add="+")
        widget.bind("<Leave>", self._hide, add="+")
        widget.bind("<ButtonPress>", self._hide, add="+")

    def _schedule(self, _event=None) -> None:
        self._cancel()
        try:
            self._after = self.widget.after(self.delay, self._show)
        except Exception:  # noqa: BLE001
            self._after = None

    def _show(self) -> None:
        self._after = None
        if self._tip is not None or not self.text:
            return
        try:
            if not self.widget.winfo_exists():
                return
            x = self.widget.winfo_rootx() + 8
            y = self.widget.winfo_rooty() + self.widget.winfo_height() + 4
        except Exception:  # noqa: BLE001
            return
        dark = ctk.get_appearance_mode() == "Dark"
        self._tip = tk.Toplevel(self.widget)
        self._tip.wm_overrideredirect(True)
        self._tip.configure(bg=T.LINE[1] if dark else T.LINE[0])
        self._tip.wm_geometry(f"+{x}+{y}")
        tk.Label(self._tip, text=self.text, justify="left", padx=16, pady=10, wraplength=760,
                 bg=T.CARD[1] if dark else T.CARD[0], fg=T.FG[1] if dark else T.FG[0],
                 font=(T.FAMILY or "Helvetica", 16)).pack(padx=1, pady=1)

    def _hide(self, _event=None) -> None:
        self._cancel()
        if self._tip is not None:
            try:
                self._tip.destroy()
            except Exception:  # noqa: BLE001
                pass
            self._tip = None

    def destroy(self) -> None:
        self._hide()

    def _cancel(self) -> None:
        if self._after is not None:
            try:
                self.widget.after_cancel(self._after)
            except Exception:  # noqa: BLE001
                pass
            self._after = None


def card(master, **kw) -> ctk.CTkFrame:
    return ctk.CTkFrame(master, fg_color=T.CARD, border_color=T.LINE, border_width=1, corner_radius=14, **kw)


def label(master, text: str, size: int = 14, bold: bool = False, muted: bool = False, color=None, **kw):
    return ctk.CTkLabel(master, text=text, font=T.font(size, bold),
                        text_color=color or (T.MUT if muted else T.FG), **kw)


def button(master, text: str, command: Callable, primary: bool = False, small: bool = False,
           width: int = 0) -> ctk.CTkButton:
    kw = dict(text=text, command=command, font=T.font(12 if small else 13, True),
              corner_radius=10, height=30 if small else 38)
    if width:
        kw["width"] = width
    if primary:
        kw.update(fg_color=T.ACC, hover_color=T.ACC_H, text_color=T.ON_ACC, border_width=0)
    else:
        kw.update(fg_color=T.BTN, hover_color=T.BTN_H, text_color=T.FG, border_width=1, border_color=T.BTN_B)
    return ctk.CTkButton(master, **kw)


def switch(master, variable, command=None) -> ctk.CTkSwitch:
    return ctk.CTkSwitch(master, text="", variable=variable, onvalue=True, offvalue=False, command=command,
                         width=44, switch_width=38, switch_height=20, progress_color=T.ACC,
                         button_color=("#2A2D34", "#FFFFFF"), button_hover_color=("#3B3F48", "#F0F0F0"), fg_color=T.OFF)


def separator(master) -> ctk.CTkFrame:
    return ctk.CTkFrame(master, height=1, fg_color=T.LINE, corner_radius=0)


def setting_row(parent, title: str, desc: str = "", control=None, first: bool = False):
    """Zeile mit Titel, Beschreibung und Bedienelement rechts. control: Funktion(master) -> Widget."""
    if not first:
        separator(parent).pack(fill="x", padx=16)
    row = ctk.CTkFrame(parent, fg_color="transparent")
    row.pack(fill="x", padx=16, pady=10)
    text = ctk.CTkFrame(row, fg_color="transparent")
    text.pack(side="left", fill="x", expand=True)
    label(text, title, 14, True).pack(anchor="w")
    desc_lbl = None
    if desc:
        desc_lbl = label(text, desc, 12, muted=True, justify="left", anchor="w", wraplength=420)
        desc_lbl.pack(anchor="w")
    widget = None
    if control is not None:
        widget = control(row)
        widget.pack(side="right", padx=(12, 0))
    return desc_lbl, widget


def open_path(path) -> None:
    """Datei oder Ordner mit dem Standardprogramm öffnen."""
    try:
        if sys.platform == "win32":
            os.startfile(str(path))  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            # Argumentliste statt Shell-Zeichenkette -> keine Shell-Einschleusung über den Pfad.
            subprocess.Popen(["open", str(path)])
        else:
            subprocess.Popen(["xdg-open", str(path)], stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL)
    except OSError as e:
        messagebox.showerror(APP_NAME, i18n.t("ui.open.error", path=path, err=e))


def set_icon(win) -> None:
    """Programm-Symbol im Fensterrahmen (verzögert, weil customtkinter sonst sein eigenes setzt)."""
    def apply() -> None:
        try:
            from PIL import ImageTk

            from .icon import make_icon_image

            photo = ImageTk.PhotoImage(make_icon_image(64))
            win._app_icon = photo  # Referenz halten, sonst wird das Bild entfernt
            win.iconphoto(False, photo)
        except Exception:  # noqa: BLE001
            pass

    win.after(300, apply)


# ---------------------------------------------------------------- Hauptfenster
class MainWindow(_Base):
    def __init__(self, app) -> None:
        super().__init__()
        self.app = app
        self.title(APP_NAME)
        self.geometry("880x560")
        self.minsize(820, 540)
        self.configure(fg_color=T.BG)
        self.protocol("WM_DELETE_WINDOW", app.on_close)
        self.watch_var = ctk.BooleanVar(value=app.settings.watch_enabled)
        self._tooltips: List[ToolTip] = []
        self._panes: List[tk.PanedWindow] = []
        self._build()
        if getattr(self, "dnd_ok", False):
            try:
                self.drop_target_register(DND_FILES)
                self.dnd_bind("<<Drop>>", self._on_drop)
            except Exception:  # noqa: BLE001
                self.dnd_ok = False
        self.refresh()
        set_icon(self)

    # ---- Aufbau
    def _build(self) -> None:
        bar = ctk.CTkFrame(self, fg_color="transparent", height=48)
        bar.pack(fill="x", padx=(16, 10), pady=(6, 0))
        logo = ctk.CTkFrame(bar, width=24, height=24, corner_radius=8, fg_color=T.ACC)
        logo.pack(side="left")
        logo.pack_propagate(False)
        ctk.CTkLabel(logo, text="3", font=T.font(13, True), text_color=T.ON_ACC).pack(expand=True)
        label(bar, APP_NAME, 15, True).pack(side="left", padx=(10, 6))
        label(bar, f"v{__version__}", 12, muted=True).pack(side="left")

        def icon_btn(img, cmd):
            return ctk.CTkButton(bar, text="", image=img, width=36, height=36, corner_radius=10,
                                 fg_color="transparent", hover_color=T.BTN, command=cmd)

        self._sun = symbols.image("sun", 20, T.MUT)
        self._moon = symbols.image("moon", 20, T.MUT)
        icon_btn(symbols.image("info", 20, T.MUT), self.app.open_info).pack(side="right")
        icon_btn(symbols.image("gear", 20, T.MUT), self.app.open_settings).pack(side="right")
        self.theme_btn = icon_btn(self._sun, self.app.toggle_theme)
        self.theme_btn.pack(side="right")
        separator(self).pack(fill="x")

        # Fußzeile (zuerst packen, damit sie unten bleibt)
        foot = ctk.CTkFrame(self, fg_color="transparent", height=44)
        foot.pack(side="bottom", fill="x")
        foot.pack_propagate(False)
        separator(self).pack(side="bottom", fill="x")
        self.backup_lbl = label(foot, "", 12, muted=True)
        self.backup_lbl.pack(side="left", padx=16)
        self.undo_btn = button(foot, i18n.t("ui.main.undo"), self.app.undo_last, small=True)
        self.undo_btn.pack(side="right", padx=16)

        bg = T.BG[1] if ctk.get_appearance_mode() == "Dark" else T.BG[0]
        sc = self._scale()  # trenner-minsizes und -position rechnen in Bildschirmpixeln
        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=16, pady=16)

        # Drei Kacheln mit ziehbaren Trentern (Groesse einstellbar, wird gespeichert)
        self._outer = tk.PanedWindow(body, orient="horizontal", bg=bg, bd=0, sashwidth=8,
                                     sashrelief="flat", opaqueresize=True)
        self._panes.append(self._outer)
        self._outer.pack(fill="both", expand=True)

        # Kachel 1: Drop-Zone
        drop = ctk.CTkFrame(self._outer, fg_color=T.DROP, border_color=T.ACC_LINE, border_width=2, corner_radius=14)
        inner = ctk.CTkFrame(drop, fg_color="transparent")
        inner.place(relx=0.5, rely=0.5, anchor="center")
        icon = ctk.CTkFrame(inner, width=64, height=64, corner_radius=20, fg_color=T.ACC_SOFT)
        icon.pack()
        icon.pack_propagate(False)
        ctk.CTkLabel(icon, text="", image=symbols.image("drop", 32, T.ACC_TXT)).pack(expand=True)
        dnd = getattr(self, "dnd_ok", False)
        self.drop_title = label(inner, "", 21, True)
        self.drop_title.pack(pady=(14, 4))
        self.drop_hint = label(inner, "", 13, muted=True, wraplength=320, justify="center")
        self.drop_hint.pack(pady=(0, 14))
        self._drop_dnd = dnd
        btns = ctk.CTkFrame(inner, fg_color="transparent")
        btns.pack()
        self.pick_files_btn = button(btns, i18n.t("ui.main.pick_files"), self.pick_files, primary=True)
        self.pick_files_btn.pack(side="left", padx=5)
        self.pick_folder_btn = button(btns, i18n.t("ui.main.pick_folder"), self.pick_folder)
        self.pick_folder_btn.pack(side="left", padx=5)
        self._outer.add(drop, stretch="always", minsize=int(260 * sc))

        # Kacheln 2 und 3: rechte Spalte, mit waagerechtem Trenner
        self._right = tk.PanedWindow(self._outer, orient="vertical", bg=bg, bd=0, sashwidth=8,
                                     sashrelief="flat", opaqueresize=True)
        self._panes.append(self._right)
        self._outer.add(self._right, stretch="never", minsize=int(240 * sc))

        watch = card(self._right)
        top = ctk.CTkFrame(watch, fg_color="transparent")
        top.pack(fill="x", padx=16, pady=(14, 0))
        self.watch_title = label(top, i18n.t("ui.main.watch"), 14, True)
        self.watch_title.pack(side="left")
        switch(top, self.watch_var, self.app.toggle_watch).pack(side="right")
        st = ctk.CTkFrame(watch, fg_color="transparent")
        st.pack(fill="x", padx=16, pady=(8, 4))
        self.status_dot = ctk.CTkLabel(st, text="", image=symbols.image("dot", 12, T.MUT))
        self.status_dot.pack(side="left")
        self.status_txt = label(st, "", 13, color=T.MUT)
        self.status_txt.pack(side="left", padx=(6, 0))
        self.folders_lbl = label(watch, "", 12, muted=True, justify="left", anchor="w", wraplength=260)
        self.folders_lbl.pack(fill="x", padx=16, pady=(0, 14))
        self._right.add(watch, stretch="never", minsize=int(100 * sc))

        recent = card(self._right)
        head = ctk.CTkFrame(recent, fg_color="transparent")
        head.pack(fill="x", padx=16, pady=(14, 6))
        self.recent_title = label(head, i18n.t("ui.main.recent"), 14, True)
        self.recent_title.pack(side="left")
        self.recent_clear_btn = ctk.CTkButton(head, text=i18n.t("ui.main.recent.clear"), width=0, height=22,
                                              corner_radius=8, font=T.font(11, True), fg_color="transparent",
                                              hover_color=T.BTN, text_color=T.MUT,
                                              command=self.app.clear_recent)
        self.recent_clear_btn.pack(side="right")
        self.recent_box = ctk.CTkFrame(recent, fg_color="transparent")
        self.recent_box.pack(fill="both", expand=True, padx=16, pady=(0, 10))
        self._right.add(recent, stretch="always", minsize=int(100 * sc))

        # Trenner: Position beim Ziehen merken, Startgroessen nach dem Aufbau setzen
        for pane in self._panes:
            pane.bind("<ButtonRelease-1>", self._save_layout)
        self.after(60, self._apply_layout)

    # ---- Kachelgroessen
    def _scale(self) -> float:
        """Bildschirm-Skalierung (HiDPI); Trenner rechnen in Bildschirmpixeln."""
        try:
            sc = float(ctk.ScalingTracker.get_widget_scaling(self))
        except Exception:  # noqa: BLE001
            sc = 1.0
        return sc if sc > 0 else 1.0

    def _apply_layout(self, tries: int = 0) -> None:
        """Startgroessen der Kacheln aus den Einstellungen setzen (0 = automatisch)."""
        s = self.app.settings
        try:
            w = self._outer.winfo_width()
            h = self._right.winfo_height()
        except Exception:  # noqa: BLE001
            return
        if w <= 1 and tries < 20:  # Fenster noch nicht vermessen -> kurz warten
            self.after(60, lambda: self._apply_layout(tries + 1))
            return
        sc = self._scale()
        if w > 1:
            left = int(s.layout_left_w * sc) if s.layout_left_w else (w - int(300 * sc))
            left = max(int(260 * sc), min(left, w - int(240 * sc)))
            try:
                self._outer.sash_place(0, left, 0)
            except Exception:  # noqa: BLE001
                pass
        if h > 1:
            top = int(s.layout_right_top_h * sc) if s.layout_right_top_h else int(190 * sc)
            top = max(int(100 * sc), min(top, h - int(110 * sc)))
            try:
                self._right.sash_place(0, 0, top)
            except Exception:  # noqa: BLE001
                pass

    def _save_layout(self, _event=None) -> None:
        """Aktuelle Kachelgroessen merken, nachdem ein Trenner gezogen wurde (logische px)."""
        sc = self._scale()
        try:
            self.app.settings.layout_left_w = int(self._outer.sash_coord(0)[0] / sc)
            self.app.settings.layout_right_top_h = int(self._right.sash_coord(0)[1] / sc)
        except Exception:  # noqa: BLE001
            return
        self.app.save_layout()

    # ---- Aktionen
    def pick_files(self) -> None:
        files = filedialog.askopenfilenames(
            parent=self, title=i18n.t("ui.main.dialog.pick_files"),
            filetypes=[(i18n.t("ui.filetype.3mf_zip"), "*.3mf *.zip"), (i18n.t("ui.filetype.all"), "*.*")])
        if files:
            self.app.process_paths(list(files))

    def pick_folder(self) -> None:
        folder = filedialog.askdirectory(parent=self, title=i18n.t("ui.main.dialog.pick_folder"))
        if folder:
            self.app.process_paths([folder])

    def _on_drop(self, event) -> None:
        try:
            self.app.process_paths(list(self.tk.splitlist(event.data)))
        except Exception as e:  # noqa: BLE001
            messagebox.showerror(APP_NAME, i18n.t("ui.main.drop.error", err=e))

    def retranslate(self) -> None:
        """Alle festen Texte neu setzen (nach einem Sprachwechsel)."""
        self.undo_btn.configure(text=i18n.t("ui.main.undo"))
        self.drop_title.configure(text=i18n.t("ui.main.drop.title_dnd") if self._drop_dnd
                                  else i18n.t("ui.main.drop.title"))
        self.drop_hint.configure(text=i18n.t("ui.main.drop.hint_no_dnd") if self._drop_dnd
                                 else i18n.t("ui.main.drop.hint"))
        self.pick_files_btn.configure(text=i18n.t("ui.main.pick_files"))
        self.pick_folder_btn.configure(text=i18n.t("ui.main.pick_folder"))
        self.watch_title.configure(text=i18n.t("ui.main.watch"))
        self.recent_title.configure(text=i18n.t("ui.main.recent"))
        self.recent_clear_btn.configure(text=i18n.t("ui.main.recent.clear"))
        self.refresh()

    # ---- Anzeige aktualisieren
    def refresh(self) -> None:
        s = self.app.settings
        self.watch_var.set(s.watch_enabled)
        text, color = self.app.status()
        self._dot_img = symbols.image("dot", 12, color)
        self.status_dot.configure(image=self._dot_img)
        self.status_txt.configure(text=text, text_color=color)
        folders = s.watch_folders
        lines: List[str] = [shorten(f, 34) for f in folders[:3]]
        if len(folders) > 3:
            lines.append(i18n.t("ui.main.folders.more", n=len(folders) - 3))
        self.folders_lbl.configure(text="\n".join(lines) if lines else i18n.t("ui.main.folders.none"))
        self.backup_lbl.configure(text=i18n.t("ui.main.backup", path=shorten(str(config.backup_dir_of(s)), 46)))
        self.theme_btn.configure(image=self._sun if ctk.get_appearance_mode() == "Dark" else self._moon)
        for tip in self._tooltips:
            tip.destroy()
        self._tooltips.clear()
        for w in self.recent_box.winfo_children():
            w.destroy()
        if not self.app.recent:
            label(self.recent_box, i18n.t("ui.main.recent.none"), 13, muted=True).pack(anchor="w", pady=4)
        for item in list(self.app.recent):
            name = item.get("name", "")
            status = item.get("status", "")
            row = ctk.CTkFrame(self.recent_box, fg_color="transparent")
            row.pack(fill="x", pady=3)
            remove = ctk.CTkButton(row, text="", image=symbols.image("close", 13, T.MUT), width=22, height=22,
                                   corner_radius=6, fg_color="transparent", hover_color=T.BTN,
                                   command=lambda it=item: self.app.remove_recent(it))
            remove.pack(side="right")
            self._tooltips.append(ToolTip(remove, i18n.t("ui.main.recent.remove")))
            txt, col = {"cleaned": (i18n.t("ui.main.recent.cleaned"), T.OK),
                        "skipped": (i18n.t("ui.main.recent.skipped"), T.MUT),
                        "error": (i18n.t("ui.main.recent.error"), T.ERR)}.get(status, (status, T.MUT))
            label(row, txt, 12, color=col).pack(side="right", padx=(6, 0))
            name_lbl = label(row, shorten(name, 22), 13, anchor="w")
            name_lbl.pack(side="left", fill="x", expand=True)
            if len(name) > 22:  # nur bei abgeschnittenem Namen den vollen Namen zeigen
                self._tooltips.append(ToolTip(name_lbl, name))


# ---------------------------------------------------------------- Einstellungen
class SettingsWindow(ctk.CTkToplevel):
    PAGE_IDS = ("auto", "clean", "program", "explorer", "log")

    def __init__(self, app) -> None:
        super().__init__()
        self.app = app
        s = app.settings
        self.s = dataclasses.replace(s, watch_folders=list(s.watch_folders))
        self.orig_language = s.language
        self._theme_choice = self.s.theme
        self._page = self.PAGE_IDS[0]
        self.title(i18n.t("ui.set.title"))
        self.geometry("880x720")
        self.minsize(800, 600)
        self.configure(fg_color=T.BG)
        self.protocol("WM_DELETE_WINDOW", self.cancel)
        names = ("watch_enabled", "watch_subfolders", "detect_zip", "skip_own_files", "remove_auxiliaries",
                 "keep_preview", "strip_paint", "strip_creator", "backup_date_folders", "notifications",
                 "check_updates")
        self.v = {n: ctk.BooleanVar(value=bool(getattr(self.s, n))) for n in names}
        self.v_auto = ctk.BooleanVar(value=autostart.is_enabled())
        self.v_menu = ctk.BooleanVar(value=shellmenu.is_installed())
        self.lang_var = ctk.StringVar(value=_lang_label(self.s.language))
        self.theme_var = ctk.StringVar(value=_theme_label(self._theme_choice))
        self._build()
        self.show(self._page)
        self.after(200, self.lift)
        set_icon(self)

    def _rebuild(self) -> None:
        """Alle Bausteine in der neuen Sprache neu aufbauen (Zustand bleibt erhalten)."""
        for w in self.winfo_children():
            w.destroy()
        self.lang_var.set(_lang_label(self.s.language))
        self.theme_var.set(_theme_label(self._theme_choice))
        self._build()
        self.show(self._page)

    def _build(self) -> None:
        bar = ctk.CTkFrame(self, fg_color="transparent", height=48)
        bar.pack(fill="x", padx=16, pady=(6, 0))
        logo = ctk.CTkFrame(bar, width=24, height=24, corner_radius=8, fg_color=T.ACC)
        logo.pack(side="left")
        logo.pack_propagate(False)
        ctk.CTkLabel(logo, text="3", font=T.font(13, True), text_color=T.ON_ACC).pack(expand=True)
        label(bar, i18n.t("ui.set.title"), 15, True).pack(side="left", padx=10)
        separator(self).pack(fill="x")

        foot = ctk.CTkFrame(self, fg_color="transparent", height=64)
        foot.pack(side="bottom", fill="x")
        separator(self).pack(side="bottom", fill="x")
        label(foot, i18n.t("ui.set.location", path=shorten(str(paths.data_dir()), 44)), 12, muted=True).pack(
            side="left", padx=20)
        button(foot, i18n.t("ui.set.save"), self.save, primary=True).pack(side="right", padx=(8, 20), pady=13)
        button(foot, i18n.t("ui.set.cancel"), self.cancel).pack(side="right", pady=13)

        main = ctk.CTkFrame(self, fg_color="transparent")
        main.pack(fill="both", expand=True)
        nav = ctk.CTkFrame(main, width=200, fg_color="transparent")
        nav.pack(side="left", fill="y", padx=14, pady=14)
        nav.pack_propagate(False)
        self.nav_btns = {}
        for pid in self.PAGE_IDS:
            b = ctk.CTkButton(nav, text=i18n.t(f"ui.set.page.{pid}"), anchor="w", height=38, corner_radius=10,
                              font=T.font(14, True), fg_color="transparent", hover_color=T.BTN, text_color=T.MUT,
                              command=lambda name=pid: self.show(name))
            b.pack(fill="x", pady=2)
            self.nav_btns[pid] = b
        sep = ctk.CTkFrame(main, width=1, fg_color=T.LINE, corner_radius=0)
        sep.pack(side="left", fill="y")
        self.content = ctk.CTkScrollableFrame(main, fg_color="transparent")
        self.content.pack(side="left", fill="both", expand=True, padx=(8, 8), pady=(8, 0))
        self.pages = {pid: ctk.CTkFrame(self.content, fg_color="transparent") for pid in self.PAGE_IDS}
        self._page_automatik(self.pages["auto"])
        self._page_bereinigen(self.pages["clean"])
        self._page_programm(self.pages["program"])
        self._page_explorer(self.pages["explorer"])
        self._page_protokoll(self.pages["log"])

    def show(self, name: str) -> None:
        self._page = name
        for pid, f in self.pages.items():
            f.pack_forget()
            self.nav_btns[pid].configure(fg_color=T.BTN if pid == name else "transparent",
                                         text_color=T.FG if pid == name else T.MUT)
        self.pages[name].pack(fill="x", padx=12, pady=8)

    # ---- Seiten
    def _heading(self, parent, text: str) -> None:
        label(parent, text, 20, True).pack(anchor="w", pady=(0, 10))

    def _sw(self, name: str):
        return lambda m: switch(m, self.v[name])

    def _page_automatik(self, f) -> None:
        self._heading(f, i18n.t("ui.set.page.auto"))
        c = card(f)
        c.pack(fill="x")
        setting_row(c, i18n.t("ui.set.auto.watch.title"), i18n.t("ui.set.auto.watch.desc"),
                    self._sw("watch_enabled"), first=True)
        self.folder_box = ctk.CTkFrame(c, fg_color="transparent")
        self.folder_box.pack(fill="x", padx=16, pady=(0, 10))
        self._render_folders()
        setting_row(c, i18n.t("ui.set.auto.subfolders"), "", self._sw("watch_subfolders"))
        setting_row(c, i18n.t("ui.set.auto.zip.title"), i18n.t("ui.set.auto.zip.desc"), self._sw("detect_zip"))
        setting_row(c, i18n.t("ui.set.auto.skipown.title"), i18n.t("ui.set.auto.skipown.desc"),
                    self._sw("skip_own_files"))

    def _render_folders(self) -> None:
        for w in self.folder_box.winfo_children():
            w.destroy()
        for folder in self.s.watch_folders:
            row = ctk.CTkFrame(self.folder_box, fg_color=T.BG, border_color=T.LINE, border_width=1, corner_radius=10)
            row.pack(fill="x", pady=3)
            label(row, shorten(folder, 54), 13).pack(side="left", padx=12, pady=6)
            button(row, i18n.t("ui.set.auto.folder.remove"), lambda fo=folder: self._remove_folder(fo),
                   small=True, width=90).pack(side="right", padx=6, pady=5)
        button(self.folder_box, i18n.t("ui.set.auto.folder.add"), self._add_folder, small=True).pack(
            anchor="w", pady=(6, 0))

    def _add_folder(self) -> None:
        folder = filedialog.askdirectory(parent=self, title=i18n.t("ui.set.auto.folder.dialog"))
        if not folder:
            return
        folder = os.path.normpath(folder)
        if folder.lower() not in [x.lower() for x in self.s.watch_folders]:
            self.s.watch_folders.append(folder)
        self._render_folders()

    def _remove_folder(self, folder: str) -> None:
        self.s.watch_folders = [x for x in self.s.watch_folders if x != folder]
        self._render_folders()

    def _page_bereinigen(self, f) -> None:
        self._heading(f, i18n.t("ui.set.page.clean"))
        c = card(f)
        c.pack(fill="x")
        setting_row(c, i18n.t("ui.set.clean.aux.title"), i18n.t("ui.set.clean.aux.desc"),
                    self._sw("remove_auxiliaries"), first=True)
        setting_row(c, i18n.t("ui.set.clean.preview.title"), i18n.t("ui.set.clean.preview.desc"),
                    self._sw("keep_preview"))
        setting_row(c, i18n.t("ui.set.clean.paint.title"), "", self._sw("strip_paint"))
        setting_row(c, i18n.t("ui.set.clean.creator.title"), i18n.t("ui.set.clean.creator.desc"),
                    self._sw("strip_creator"))
        desc, _ = setting_row(c, i18n.t("ui.set.clean.backup.title"), shorten(str(config.backup_dir_of(self.s)), 56),
                              lambda m: button(m, i18n.t("ui.set.clean.backup.change"), self._change_backup, small=True))
        self.backup_desc = desc
        setting_row(c, i18n.t("ui.set.clean.dates.title"), "", self._sw("backup_date_folders"))

    def _change_backup(self) -> None:
        folder = filedialog.askdirectory(parent=self, title=i18n.t("ui.set.clean.backup.dialog"),
                                         initialdir=str(config.backup_dir_of(self.s)))
        if folder:
            self.s.backup_dir = os.path.normpath(folder)
            self.backup_desc.configure(text=shorten(self.s.backup_dir, 56))

    def _page_programm(self, f) -> None:
        self._heading(f, i18n.t("ui.set.page.program"))
        c = card(f)
        c.pack(fill="x")
        can = autostart.supported()
        _, w = setting_row(c, i18n.t("ui.set.prog.autostart.title"),
                           i18n.t("ui.set.prog.autostart.desc") if can else i18n.t("ui.set.prog.autostart.disabled"),
                           lambda m: switch(m, self.v_auto), first=True)
        if not can and w is not None:
            w.configure(state="disabled")
        setting_row(c, i18n.t("ui.set.prog.notify.title"), i18n.t("ui.set.prog.notify.desc"),
                    self._sw("notifications"))
        setting_row(c, i18n.t("ui.set.prog.updates.title"), i18n.t("ui.set.prog.updates.desc"),
                    self._sw("check_updates"))
        setting_row(c, i18n.t("ui.set.prog.lang.title"), i18n.t("ui.set.prog.lang.desc"),
                    lambda m: ctk.CTkSegmentedButton(
                        m, values=[_lang_label(c2) for c2 in i18n.LANGUAGES], variable=self.lang_var,
                        command=self._on_lang, font=T.font(12, True), selected_color=T.ACC,
                        selected_hover_color=T.ACC_H, text_color=T.FG, unselected_color=T.BTN,
                        unselected_hover_color=T.BTN_H, fg_color=T.BTN))
        setting_row(c, i18n.t("ui.set.prog.theme.title"), i18n.t("ui.set.prog.theme.desc"),
                    lambda m: ctk.CTkSegmentedButton(
                        m, values=[_theme_label(c2) for c2 in THEME_CODES], variable=self.theme_var,
                        command=self._on_theme, font=T.font(12, True), selected_color=T.ACC,
                        selected_hover_color=T.ACC_H, text_color=T.FG, unselected_color=T.BTN,
                        unselected_hover_color=T.BTN_H, fg_color=T.BTN))
        label(f, i18n.t("ui.set.prog.tray_note"), 12, muted=True, wraplength=520, justify="left").pack(
            anchor="w", pady=(12, 0))

    def _on_lang(self, label_text: str) -> None:
        code = _lang_code(label_text)
        if code == self.s.language:
            return
        self.s.language = code
        self.app.apply_language(code)  # sofort wirksam (noch nicht gespeichert)
        self._rebuild()

    def _on_theme(self, label_text: str) -> None:
        self._theme_choice = _theme_code(label_text)

    def _page_explorer(self, f) -> None:
        self._heading(f, i18n.t("ui.set.page.explorer"))
        c = card(f)
        c.pack(fill="x")
        can = shellmenu.supported()
        _, w = setting_row(
            c, i18n.t("ui.set.exp.menu.title"),
            i18n.t("ui.set.exp.menu.desc") if can else i18n.t("ui.set.exp.menu.disabled"),
            lambda m: switch(m, self.v_menu), first=True)
        if not can and w is not None:
            w.configure(state="disabled")
        self.slicer_desc, _ = setting_row(c, i18n.t("ui.set.exp.slicer.title"), self._slicer_text(),
                                          self._slicer_buttons)

    def _slicer_text(self) -> str:
        path = self.s.slicer_path or i18n.t("ui.set.exp.slicer.notset")
        return i18n.t("ui.set.exp.slicer.desc", path=shorten(path, 48))

    def _slicer_buttons(self, master):
        box = ctk.CTkFrame(master, fg_color="transparent")
        button(box, i18n.t("ui.set.exp.slicer.pick"), self._pick_slicer, small=True).pack(side="left", padx=(0, 6))
        button(box, i18n.t("ui.set.exp.slicer.clear"), self._clear_slicer, small=True).pack(side="left")
        return box

    def _pick_slicer(self) -> None:
        path = filedialog.askopenfilename(parent=self, title=i18n.t("ui.set.exp.slicer.dialog"),
                                          filetypes=[(i18n.t("ui.filetype.programs"), "*.exe"),
                                                     (i18n.t("ui.filetype.all"), "*.*")])
        if path:
            self.s.slicer_path = os.path.normpath(path)
            self.slicer_desc.configure(text=self._slicer_text())

    def _clear_slicer(self) -> None:
        self.s.slicer_path = ""
        self.slicer_desc.configure(text=self._slicer_text())

    def _page_protokoll(self, f) -> None:
        self._heading(f, i18n.t("ui.set.page.log"))
        c = card(f)
        c.pack(fill="x")
        setting_row(c, i18n.t("ui.set.log.title"), i18n.t("ui.set.log.desc"),
                    lambda m: button(m, i18n.t("ui.set.log.show"),
                                     lambda: open_path(journal.log_path()), small=True), first=True)
        setting_row(c, i18n.t("ui.set.log.data.title"), shorten(str(paths.data_dir()), 56),
                    lambda m: button(m, i18n.t("ui.set.open"), lambda: open_path(paths.data_dir()), small=True))
        setting_row(c, i18n.t("ui.set.log.backup.title"), shorten(str(config.backup_dir_of(self.s)), 56),
                    lambda m: button(m, i18n.t("ui.set.open"),
                                     lambda: open_path(config.backup_dir_of(self.s)), small=True))

    # ---- Speichern/Abbrechen
    def save(self) -> None:
        s = self.s
        for n, var in self.v.items():
            setattr(s, n, bool(var.get()))
        s.theme = self._theme_choice
        self.app.apply_settings(s, autostart_on=bool(self.v_auto.get()), menu_on=bool(self.v_menu.get()))
        self.destroy()

    def cancel(self) -> None:
        if self.s.language != self.orig_language:
            self.s.language = self.orig_language
            self.app.apply_language(self.orig_language)  # Sprachwechsel zurücknehmen
        self.destroy()


# ---------------------------------------------------------------- Info
class InfoWindow(ctk.CTkToplevel):
    def __init__(self, app) -> None:
        super().__init__()
        self.app = app
        self.title(i18n.t("ui.info.title", app=APP_NAME))
        self.geometry("560x560")
        self.resizable(False, False)
        self.configure(fg_color=T.BG)
        logo = ctk.CTkFrame(self, width=56, height=56, corner_radius=18, fg_color=T.ACC)
        logo.pack(pady=(28, 0))
        logo.pack_propagate(False)
        ctk.CTkLabel(logo, text="3", font=T.font(28, True), text_color=T.ON_ACC).pack(expand=True)
        label(self, APP_NAME, 22, True).pack(pady=(10, 0))
        label(self, i18n.t("ui.info.tagline", ver=__version__, author=AUTHOR), 13, muted=True).pack()
        label(self, i18n.t("ui.info.desc"), 13, muted=True, wraplength=420, justify="center").pack(pady=(8, 12))
        c = card(self)
        c.pack(fill="x", padx=32)
        steps = (i18n.t("ui.info.step1"), i18n.t("ui.info.step2"),
                 i18n.t("ui.info.step3"), i18n.t("ui.info.step4"))
        for i, text in enumerate(steps, 1):
            row = ctk.CTkFrame(c, fg_color="transparent")
            row.pack(fill="x", padx=16, pady=(12 if i == 1 else 4, 12 if i == len(steps) else 4))
            label(row, str(i), 14, True, color=T.ACC_TXT).pack(side="left", anchor="n", padx=(0, 12))
            label(row, text, 13, wraplength=400, justify="left", anchor="w").pack(side="left", fill="x")
        btns = ctk.CTkFrame(self, fg_color="transparent")
        btns.pack(pady=18)
        button(btns, i18n.t("ui.info.github"), lambda: webbrowser.open(PROJECT_URL), primary=True).pack(
            side="left", padx=4)
        button(btns, i18n.t("ui.info.licenses"),
               lambda: messagebox.showinfo(i18n.t("ui.info.licenses"),
                                           i18n.t("ui.info.third_party", app=APP_NAME, lic=LICENSE_NAME),
                                           parent=self)).pack(side="left", padx=4)
        button(btns, i18n.t("ui.info.open_backup"),
               lambda: open_path(config.backup_dir_of(app.settings))).pack(side="left", padx=4)
        bottom = ctk.CTkFrame(self, fg_color="transparent")
        bottom.pack(side="bottom", fill="x", padx=20, pady=14)
        button(bottom, i18n.t("ui.info.update_btn"), lambda: app.check_updates(interactive=True),
               small=True).pack(side="left")
        label(bottom, i18n.t("ui.info.footer", lic=LICENSE_NAME), 11, muted=True).pack(side="right")
        self.after(200, self.lift)
        set_icon(self)
