"""Datei-Menü für .3mf-Dateien (Windows-Explorer, Linux-Dateimanager, macOS-Finder).

Öffentliche Fassade; die Arbeit je System steckt in threemf_cleaner/integration/.
Unter Windows erscheint der Eintrag im alten Menü ("Weitere Optionen anzeigen").
"""
from __future__ import annotations

from . import i18n
from .integration import backend


def supported() -> bool:
    return backend() is not None


def is_installed() -> bool:
    impl = backend()
    return impl.menu_is_installed() if impl is not None else False


def install(with_slicer: bool = False) -> None:
    """Trägt den Menüeintrag ein. Mit with_slicer kommt "bereinigen und öffnen" dazu."""
    impl = backend()
    if impl is None:
        raise OSError(i18n.t("menu.err.unsupported"))
    impl.menu_install(with_slicer)


def uninstall() -> None:
    impl = backend()
    if impl is None:
        raise OSError(i18n.t("menu.err.unsupported"))
    impl.menu_uninstall()
