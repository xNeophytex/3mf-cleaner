"""Verbindet Kern, Protokoll und mehrere Dateien/Ordner."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Iterable, List, Set

from . import journal
from .core import Options, Result, clean_file


def expand_paths(args: Iterable, detect_zip: bool = True) -> List[Path]:
    """Ordner werden (nicht rekursiv) durch ihre 3MF- (und ZIP-)Dateien ersetzt. Doppelte entfallen."""
    out: List[Path] = []
    seen: Set[str] = set()

    def add(p: Path) -> None:
        key = os.path.normcase(os.path.abspath(str(p)))
        if key not in seen:
            seen.add(key)
            out.append(p)

    for a in args:
        p = Path(a)
        if p.is_dir():
            try:
                children = sorted(p.iterdir(), key=lambda c: c.name.lower())
            except OSError:
                add(p)
                continue
            for c in children:
                ext = c.suffix.lower()
                if c.is_file() and (ext == ".3mf" or (detect_zip and ext == ".zip")):
                    add(c)
        else:
            add(p)
    return out


def process(paths_: Iterable, opts: Options, log: bool = True) -> List[Result]:
    results: List[Result] = []
    for p in expand_paths(paths_, opts.detect_zip):
        res = clean_file(p, opts)
        if log and not opts.dry_run:
            journal.record(res)
        results.append(res)
    return results
