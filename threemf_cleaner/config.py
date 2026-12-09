"""Einstellungen (JSON im Datenordner). Fehlende oder fehlerhafte Werte -> Standard."""
from __future__ import annotations

import json
import os
import tempfile
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

from . import i18n, paths
from .core import Options

THEMES = ("dark", "light", "system")


@dataclass
class Settings:
    remove_auxiliaries: bool = False  # Standard aus; Auxiliaries/ bleibt erhalten
    keep_preview: bool = True  # Vorschaubild (Metadata/*.png) behalten -> Mini-Bild im Ordner
    strip_paint: bool = False
    strip_creator: bool = False  # Slicer-, Profil- und Designer-Angaben im Modell entfernen
    backup_dir: str = ""  # leer = Standardordner
    backup_date_folders: bool = False
    detect_zip: bool = True
    skip_own_files: bool = True  # gilt für die Ordnerüberwachung
    watch_enabled: bool = False
    watch_folders: list = field(default_factory=list)
    watch_subfolders: bool = False
    notifications: bool = True
    check_updates: bool = False  # Standard aus; nur auf Wunsch ins Netz
    slicer_path: str = ""  # für "bereinigen und im Slicer öffnen" (Explorer-Menü)
    language: str = "de"  # de | en | system
    theme: str = "dark"  # dark | light | system
    recent_hidden: list = field(default_factory=list)  # Kennungen aus "Zuletzt bearbeitet" ausgeblendet
    recent_cleared: str = ""  # Zeitstempel; aeltere Eintraege werden in der Liste ausgeblendet
    layout_left_w: int = 0  # Breite der linken Kachel in px (0 = automatisch)
    layout_right_top_h: int = 0  # Hoehe der oberen rechten Kachel in px (0 = automatisch)


def config_path() -> Path:
    return paths.data_dir() / "config.json"


def load() -> Settings:
    s = Settings()
    try:
        raw = json.loads(config_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return s
    if not isinstance(raw, dict):
        return s
    for f in fields(Settings):
        if f.name not in raw:
            continue
        cur, val = getattr(s, f.name), raw[f.name]
        if isinstance(cur, list):
            if isinstance(val, list):
                setattr(s, f.name, [x for x in val if isinstance(x, str) and x])
        elif type(val) is type(cur):
            setattr(s, f.name, val)
    if s.theme not in THEMES:
        s.theme = "dark"
    if s.language not in i18n.LANGUAGES:
        s.language = i18n.DEFAULT
    return s


def save(s: Settings) -> None:
    path = config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(asdict(s), fh, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def backup_dir_of(s: Settings) -> Path:
    return Path(s.backup_dir) if s.backup_dir else paths.default_backup_dir()


def to_options(s: Settings, *, skip_own: bool = False, dry_run: bool = False) -> Options:
    return Options(
        remove_auxiliaries=s.remove_auxiliaries,
        keep_preview=s.keep_preview,
        strip_paint=s.strip_paint,
        strip_creator=s.strip_creator,
        backup_dir=backup_dir_of(s),
        backup_date_folders=s.backup_date_folders,
        detect_zip=s.detect_zip,
        skip_own=skip_own,
        dry_run=dry_run,
    )
