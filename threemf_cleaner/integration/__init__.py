"""Betriebssystem-Schicht: alles, was sich je System unterscheidet, an einer Stelle.

Der Kern und die Oberfläche bleiben plattformunabhängig; sie rufen nur die beiden
öffentlichen Module `autostart` (Anmelde-Autostart) und `shellmenu` (Datei-Menü)
auf. Diese wählen hier zur Laufzeit das passende System-Backend.

Damit sind die Tests in der Lage, das Verhalten jedes Systems nachzustellen: die
Auswahl geschieht bei jedem Aufruf über `sys.platform` und nicht schon beim Import.

Backends (je System eine Datei):
    windows.py   Registry (Autostart und Explorer-Menü)
    linux.py     freedesktop-Autostart (.desktop) und Dateimanager-Menü
    macos.py     LaunchAgent (Autostart) und Finder-Schnellaktion
"""
from __future__ import annotations

import sys
from types import ModuleType
from typing import Optional

__all__ = ["backend", "SUPPORTED_PLATFORMS"]

# Systeme mit eigener Integration (Reihenfolge = Prüfreihenfolge)
SUPPORTED_PLATFORMS = ("win32", "linux", "darwin")


def _load(name: str) -> ModuleType:
    from importlib import import_module

    return import_module(f"{__name__}.{name}")


def backend() -> Optional[ModuleType]:
    """Das Backend-Modul für das laufende System oder None (nicht unterstützt)."""
    platform = sys.platform
    if platform == "win32":
        return _load("windows")
    if platform == "darwin":
        return _load("macos")
    if platform.startswith("linux"):
        return _load("linux")
    return None
