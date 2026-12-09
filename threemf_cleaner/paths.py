"""Betriebssystem-abhaengige Ordner (eigene Schicht, damit der Kern portabel bleibt)."""
from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import List, Sequence

from . import APP_NAME

ENV_HOME = "THREEMF_CLEANER_HOME"  # ueberschreibt den Datenordner (Tests, Sonderfaelle)


def home_dir() -> Path:
    return Path.home()


def program_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def program_argv(args: Sequence[str] = ()) -> List[str]:
    """Programmstart als Argumentliste (für LaunchAgent und Befehl ohne Anführungszeichen)."""
    if getattr(sys, "frozen", False):
        return [str(sys.executable), *args]
    exe = Path(sys.executable)
    pyw = exe.with_name("pythonw.exe")  # ohne Konsolenfenster (unter Windows)
    runner = pyw if pyw.is_file() else exe
    return [str(runner), str(program_dir() / "cleaner.py"), *args]


def program_command_base() -> str:
    """Startbefehl ohne Zusatzargumente, jeder Teil in Anführungszeichen."""
    return " ".join(f'"{part}"' for part in program_argv())


def program_command(args: str) -> str:
    """Befehl zum Starten des Programms (für Autostart und Explorer-Menü), mit Anführungszeichen."""
    return f"{program_command_base()} {args}" if args else program_command_base()


def is_portable() -> bool:
    """Portabel-Modus: Datei 'portable.txt' liegt neben dem Programm."""
    return (program_dir() / "portable.txt").is_file()


def data_dir() -> Path:
    """Ordner für Einstellungen, Protokoll und Merkliste."""
    env = os.environ.get(ENV_HOME)
    if env:
        return Path(env)
    if is_portable():
        return program_dir() / "Daten"
    if sys.platform == "win32":
        base = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
        return Path(base) / APP_NAME
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / APP_NAME
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "3mf-cleaner"


def documents_dir() -> Path:
    """Dokumente-Ordner des Benutzers (unter Windows auch bei umgeleitetem Ordner)."""
    if sys.platform == "win32":
        try:
            import winreg

            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders",
            )
            try:
                value, _ = winreg.QueryValueEx(key, "Personal")
            finally:
                winreg.CloseKey(key)
            p = Path(os.path.expandvars(value))
            if p.is_dir():
                return p
        except Exception:
            pass
    docs = Path.home() / "Documents"
    return docs if docs.is_dir() else Path.home()


def default_backup_dir() -> Path:
    if os.environ.get(ENV_HOME):
        return data_dir() / "Sicherung"
    if is_portable():
        return program_dir() / "Sicherung"
    return documents_dir() / APP_NAME / "Sicherung"
