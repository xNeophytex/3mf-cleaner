"""System-Backend für Linux: Autostart nach freedesktop-Vorgabe und Datei-Menü.

Autostart:  eine .desktop-Datei in $XDG_CONFIG_HOME/autostart (gelesen von der
            Sitzungsverwaltung von GNOME, KDE, Xfce ...). Keine Systemrechte nötig.

Datei-Menü: Es gibt unter Linux keine einheitliche Stelle. Deshalb werden drei
            übliche Wege beschrieben (alle nur für den aktuellen Benutzer):
              - $XDG_DATA_HOME/applications/3mf-cleaner.desktop
                (meldet das Programm als Öffner für .3mf an -> "Öffnen mit")
              - $XDG_DATA_HOME/nautilus/scripts/...  (GNOME/Nautilus: Rechtsklick)
              - $XDG_DATA_HOME/kio/servicemenus/...  (KDE/Dolphin: Rechtsklick)
            Je nach Dateimanager wirkt der eine oder andere Eintrag; fehlt der
            passende Ordner, wird die Datei trotzdem abgelegt (harmlos).
"""
from __future__ import annotations

import os
from pathlib import Path

from .. import i18n, paths

APP_ID = "3mf-cleaner"
AUTOSTART_FILE = f"{APP_ID}.desktop"


# ----------------------------------------------------------------- Ordner
def _config_home() -> Path:
    return Path(os.environ.get("XDG_CONFIG_HOME") or (paths.home_dir() / ".config"))


def _data_home() -> Path:
    return Path(os.environ.get("XDG_DATA_HOME") or (paths.home_dir() / ".local" / "share"))


def autostart_path() -> Path:
    return _config_home() / "autostart" / AUTOSTART_FILE


def applications_path() -> Path:
    return _data_home() / "applications" / AUTOSTART_FILE


def nautilus_dir() -> Path:
    return _data_home() / "nautilus" / "scripts"


def servicemenu_path() -> Path:
    return _data_home() / "kio" / "servicemenus" / AUTOSTART_FILE


# ----------------------------------------------------------------- Hilfen
def _escape(command: str) -> str:
    """Ein Exec-Feld nach freedesktop-Regeln absichern (% ist ein Platzhalter)."""
    for a, b in (("\\", "\\\\"), ("`", "\\`"), ("$", "\\$"), ('"', '\\"'), ("%", "%%")):
        command = command.replace(a, b)
    return command


def _exec(args: str = "") -> str:
    base = _escape(paths.program_command_base())
    return f"{base} {args}".rstrip()


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def _remove(path: Path) -> None:
    try:
        path.unlink()
    except FileNotFoundError:
        pass


def _desktop_entry(name: str, exec_line: str, extra: str = "") -> str:
    lines = [
        "[Desktop Entry]",
        "Type=Application",
        "Version=1.0",
        f"Name={name}",
        f"Comment={i18n.t('linux.comment')}",
        f"Exec={exec_line}",
        "Terminal=false",
        "Categories=Utility;",
    ]
    if extra:
        lines.extend(extra.splitlines())
    return "\n".join(lines) + "\n"


# ----------------------------------------------------------------- Autostart
def autostart_command() -> str:
    return paths.program_command("--tray")


def autostart_is_enabled() -> bool:
    return autostart_path().is_file()


def autostart_set_enabled(on: bool) -> None:
    if on:
        text = _desktop_entry(
            paths.APP_NAME,
            _exec("--tray"),
            "X-GNOME-Autostart-enabled=true\nStartupNotify=false\nHidden=false",
        )
        _write(autostart_path(), text)
    else:
        _remove(autostart_path())


# ----------------------------------------------------------------- Datei-Menü
def menu_is_installed() -> bool:
    return applications_path().is_file()


def _nautilus_script(open_after: bool) -> str:
    args = "--from-menu --open" if open_after else "--from-menu"
    base = _escape(paths.program_command_base())
    return (
        "#!/bin/sh\n"
        f"# {paths.APP_NAME} - Nautilus-Skript\n"
        f'if [ "$#" -gt 0 ]; then exec {base} {args} "$@"; fi\n'
        'IFS="$(printf \'\\n\')"\n'
        f"exec {base} {args} $NAUTILUS_SCRIPT_SELECTED_FILE_PATHS\n"
    )


def _nautilus_file(open_after: bool) -> Path:
    name = i18n.t("menu.clean_open") if open_after else i18n.t("menu.clean")
    return nautilus_dir() / name


def _service_menu(with_slicer: bool) -> str:
    actions = ["clean"] + (["clean_open"] if with_slicer else [])
    lines = [
        "[Desktop Entry]",
        "Type=Service",
        f"Name={paths.APP_NAME}",
        "MimeType=model/3mf;application/x-3mf;",
        f"Actions={';'.join(actions)};",
        "",
        "[Desktop Action clean]",
        f"Name={i18n.t('menu.clean')}",
        f"Exec={_exec('--from-menu %F')}",
    ]
    if with_slicer:
        lines += [
            "",
            "[Desktop Action clean_open]",
            f"Name={i18n.t('menu.clean_open')}",
            f"Exec={_exec('--from-menu --open %F')}",
        ]
    return "\n".join(lines) + "\n"


def menu_install(with_slicer: bool = False) -> None:
    _write(
        applications_path(),
        _desktop_entry(
            paths.APP_NAME,
            _exec("--from-menu %F"),
            "MimeType=model/3mf;application/x-3mf;\nStartupNotify=false",
        ),
    )
    script = _nautilus_file(False)
    _write(script, _nautilus_script(False))
    script.chmod(0o755)
    open_script = _nautilus_file(True)
    if with_slicer:
        _write(open_script, _nautilus_script(True))
        open_script.chmod(0o755)
    else:
        _remove(open_script)
    _write(servicemenu_path(), _service_menu(with_slicer))


def menu_uninstall() -> None:
    for path in (applications_path(), _nautilus_file(False), _nautilus_file(True), servicemenu_path()):
        _remove(path)
