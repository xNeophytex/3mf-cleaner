"""Prüft optional, ob auf GitHub eine neuere Version vorliegt.

Netzzugriff findet nur statt, wenn der Nutzer den Schalter "Nach Updates suchen"
einschaltet oder im Info-Fenster den Knopf drückt. Das Programm bleibt sonst
vollständig offline. Netz- und API-Fehler werden vom Aufrufer behandelt, damit
die Prüfung nie störend wirkt.
"""
from __future__ import annotations

import json
import urllib.request
from typing import Optional

from . import PROJECT_URL, __version__

# GitHub liefert die neueste Veröffentlichung als JSON; "latest" ist das neueste
# Release (nicht das neueste Tag) und passt damit zum Release-Workflow.
API_URL = "https://api.github.com/repos/xNeophytex/3mf-cleaner/releases/latest"
RELEASES_URL = f"{PROJECT_URL}/releases/latest"
TIMEOUT = 4  # Sekunden


def parse_version(text: str) -> tuple:
    """'v0.2.1' -> (0, 2, 1). Nicht-Ziffern werden verworfen, fehlende Teile werden 0."""
    parts = []
    for chunk in text.strip().lstrip("vV").split("."):
        digits = "".join(c for c in chunk if c.isdigit())
        parts.append(int(digits) if digits else 0)
    while len(parts) < 3:
        parts.append(0)
    return tuple(parts[:3])


def is_newer(latest: str, current: str = __version__) -> bool:
    """True, wenn 'latest' (z. B. 'v0.2.0') neuer ist als 'current'."""
    return parse_version(latest) > parse_version(current)


def fetch_latest() -> Optional[str]:
    """Tag der neuesten Veröffentlichung holen. Wirft bei Netz-/API-Fehlern."""
    req = urllib.request.Request(
        API_URL, headers={"User-Agent": f"3MF-Cleaner/{__version__}",
                          "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
        data = json.load(resp)
    tag = str(data.get("tag_name") or "").strip()
    return tag or None


def check(current: str = __version__) -> Optional[str]:
    """Neuere Version zurückgeben (ohne 'v'), sonst None. Wirft bei Netzfehlern."""
    latest = fetch_latest()
    if latest and is_newer(latest, current):
        return latest.lstrip("vV")
    return None
