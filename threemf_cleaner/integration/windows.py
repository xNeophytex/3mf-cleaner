"""System-Backend für Windows: Registry für Autostart und Explorer-Menü.

Nur der aktuelle Benutzer (HKEY_CURRENT_USER), keine Administratorrechte.
"""
from __future__ import annotations

import sys
from typing import Dict

from .. import APP_NAME, i18n, paths

# ----------------------------------------------------------------- Autostart
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def autostart_command() -> str:
    """Befehl, der beim Anmelden ausgeführt wird (startet minimiert im Tray)."""
    return paths.program_command("--tray")


def autostart_is_enabled() -> bool:
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            value, _ = winreg.QueryValueEx(key, APP_NAME)
        return bool(value)
    except OSError:
        return False


def autostart_set_enabled(on: bool) -> None:
    """Schaltet den Autostart ein oder aus. Wirft OSError bei Problemen."""
    import winreg

    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
        if on:
            winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, autostart_command())
        else:
            try:
                winreg.DeleteValue(key, APP_NAME)
            except FileNotFoundError:
                pass


# ----------------------------------------------------------------- Datei-Menü
BASE = r"Software\Classes\SystemFileAssociations\.3mf\shell"
CLEAN = "3MFCleaner"
OPEN = "3MFCleanerOpen"


def menu_labels() -> Dict[str, str]:
    return {CLEAN: i18n.t("menu.clean"), OPEN: i18n.t("menu.clean_open")}


def menu_commands() -> Dict[str, str]:
    return {
        CLEAN: paths.program_command('--from-menu "%1"'),
        OPEN: paths.program_command('--from-menu --open "%1"'),
    }


def _icon() -> str:
    return f'"{sys.executable}",0' if getattr(sys, "frozen", False) else ""


def menu_is_installed() -> bool:
    import winreg

    try:
        winreg.CloseKey(winreg.OpenKey(winreg.HKEY_CURRENT_USER, f"{BASE}\\{CLEAN}"))
        return True
    except OSError:
        return False


def _write(verb: str, command: str) -> None:
    import winreg

    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, f"{BASE}\\{verb}", 0, winreg.KEY_WRITE) as key:
        winreg.SetValueEx(key, "", 0, winreg.REG_SZ, menu_labels()[verb])
        if _icon():
            winreg.SetValueEx(key, "Icon", 0, winreg.REG_SZ, _icon())
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, f"{BASE}\\{verb}\\command", 0, winreg.KEY_WRITE) as key:
        winreg.SetValueEx(key, "", 0, winreg.REG_SZ, command)


def _delete(verb: str) -> None:
    import winreg

    for sub in (f"{BASE}\\{verb}\\command", f"{BASE}\\{verb}"):
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, sub)
        except FileNotFoundError:
            pass


def menu_install(with_slicer: bool = False) -> None:
    """Trägt den Menüeintrag ein. Mit with_slicer kommt "bereinigen und im Slicer öffnen" dazu."""
    cmds = menu_commands()
    _write(CLEAN, cmds[CLEAN])
    if with_slicer:
        _write(OPEN, cmds[OPEN])
    else:
        _delete(OPEN)


def menu_uninstall() -> None:
    _delete(OPEN)
    _delete(CLEAN)
