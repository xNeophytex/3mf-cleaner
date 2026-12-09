"""Autostart beim Anmelden (Windows, Linux, macOS).

Diese Datei ist nur die öffentliche Fassade; die eigentliche Arbeit je System
steckt in threemf_cleaner/integration/ (siehe dort). So bleibt der übrige Code
unabhängig vom Betriebssystem.
"""
from __future__ import annotations

from . import i18n, paths
from .integration import backend


def supported() -> bool:
    return backend() is not None


def command() -> str:
    """Befehl, der beim Anmelden ausgeführt wird (startet minimiert im Tray)."""
    return paths.program_command("--tray")


def is_enabled() -> bool:
    impl = backend()
    return impl.autostart_is_enabled() if impl is not None else False


def set_enabled(on: bool) -> None:
    """Schaltet den Autostart ein oder aus. Wirft OSError bei Problemen."""
    impl = backend()
    if impl is None:
        raise OSError(i18n.t("autostart.err.unsupported"))
    impl.autostart_set_enabled(on)
