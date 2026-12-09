"""Letzte Bereinigung rückgängig machen (Original aus der Sicherung zurückholen)."""
from __future__ import annotations

import os
import shutil
import tempfile
import uuid
from pathlib import Path
from typing import Optional, Tuple

from . import i18n, journal


def _ident(e: dict) -> Optional[str]:
    return e.get("id") or e.get("time")


def undoable() -> Optional[dict]:
    """Letzter Eintrag der Merkliste, der noch nicht rückgängig gemacht wurde."""
    entries = journal.read_journal()
    undone = {e.get("undo_of") for e in entries if e.get("undo_of")}
    for e in reversed(entries):
        if e.get("undo_of"):
            continue
        if _ident(e) in undone:
            continue
        if e.get("backup") and e.get("source"):
            return e
    return None


def undo(entry: dict) -> Tuple[bool, str]:
    """Stellt das Original wieder her. Überschreibt nichts, was sich seitdem geändert hat."""
    try:
        backup = Path(entry["backup"])
        source = Path(entry["source"])
        output = Path(entry.get("output") or entry["source"])
    except (KeyError, TypeError):
        return False, i18n.t("undo.err.incomplete")
    if not backup.is_file():
        return False, i18n.t("undo.err.no_backup", path=backup)
    if not source.parent.is_dir():
        return False, i18n.t("undo.err.no_folder", path=source.parent)
    if output.exists():
        try:
            size = output.stat().st_size
        except OSError as e:
            return False, i18n.t("undo.err.unreadable", err=e)
        if size != entry.get("size_after"):
            return False, i18n.t("undo.err.changed", path=backup)
    if output != source and source.exists():
        return False, i18n.t("undo.err.exists", path=source)
    tmp = ""
    try:
        fd, tmp = tempfile.mkstemp(prefix=".3mfclean-", suffix=".tmp", dir=str(source.parent))
        os.close(fd)
        shutil.copy2(backup, tmp)
        os.replace(tmp, source)
        tmp = ""
    except OSError as e:
        if tmp:
            try:
                os.unlink(tmp)
            except OSError:
                pass
        return False, i18n.t("undo.err.restore", err=e)
    note = ""
    if output != source:
        try:
            output.unlink()
        except FileNotFoundError:
            pass
        except OSError as e:
            note = i18n.t("undo.note.delete", err=e)
    journal.append_journal({
        "id": uuid.uuid4().hex,
        "time": journal.now_text(),
        "undo_of": _ident(entry),
        "source": str(source),
    })
    journal.log(f"[undo] {source} - aus der Sicherung wiederhergestellt: {backup}")
    return True, i18n.t("undo.ok", name=source.name, note=note)
