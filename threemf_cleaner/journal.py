"""Protokoll (Textdatei) und Merkliste der Sicherungen (JSON-Zeilen). Fehler hier brechen nie ab."""
from __future__ import annotations

import json
import os
import uuid
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from . import paths
from .core import Result

LOG_MAX = 5 * 1024 * 1024


def log_path() -> Path:
    return paths.data_dir() / "protokoll.log"


def journal_path() -> Path:
    return paths.data_dir() / "sicherungen.jsonl"


def now_text() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _append(path: Path, text: str) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.suffix == ".log" and path.exists() and path.stat().st_size > LOG_MAX:
            os.replace(path, path.with_suffix(".log.old"))
        with open(path, "a", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
    except OSError:
        pass


def log(text: str) -> None:
    _append(log_path(), f"{now_text()}  {text}\n")


def append_journal(entry: dict) -> None:
    _append(journal_path(), json.dumps(entry, ensure_ascii=False) + "\n")


def read_journal() -> List[dict]:
    out: List[dict] = []
    try:
        with open(journal_path(), "r", encoding="utf-8") as fh:
            for line in fh:
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                if isinstance(e, dict):
                    out.append(e)
    except OSError:
        pass
    return out


def record(res: Result) -> Optional[str]:
    """Schreibt ins Protokoll und in die Merkliste; gibt die Kennung des Eintrags zurück."""
    log(f"[{res.status}] {res.source} - {res.message}")
    if res.status == "cleaned":
        eid = uuid.uuid4().hex
        res.journal_id = eid
        append_journal({
            "id": eid,
            "time": now_text(),
            "source": str(res.source),
            "output": str(res.output) if res.output else None,
            "backup": str(res.backup) if res.backup else None,
            "size_before": res.size_before,
            "size_after": res.size_after,
        })
        return eid
    return None
