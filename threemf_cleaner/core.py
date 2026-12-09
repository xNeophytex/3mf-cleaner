"""Kern: Metadata/ (und optional mehr) aus einer 3MF entfernen.

Reiner Python-Code ohne Betriebssystem-Teile, ohne Ausgaben, ohne Logging.
Grundregeln: Erst Sicherung, dann in eine Temp-Datei schreiben, prüfen,
erst dann das Original ersetzen. Bei jedem Fehler bleibt das Original unverändert.
"""
from __future__ import annotations

import filecmp
import os
import re
import shutil
import tempfile
import threading
import zipfile
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Callable, Dict, List, Optional, Set, Tuple
from urllib.parse import unquote

from . import i18n

MAIN_MODEL = "3d/3dmodel.model"
RELS_NAME = "_rels/.rels"
SLICE_INFO = "metadata/slice_info.config"
MODEL_SETTINGS = "metadata/model_settings.config"
# Fremde Angaben im Modell: Slicer, Druckprofil, Designer und Konto-Kennungen.
# Titel, Beschreibung, Datum und Format-Hinweise bleiben ausdrücklich stehen.
FOREIGN_NAMES = (rb"application|copyright|license|licenseterms|origin|creator|"
                 rb"design[^\"']*|profile[^\"']*")
OWN_MARKERS = (b"X-ACNext-",)  # Anycubic Slicer Next, in Metadata/slice_info.config
CHUNK = 1 << 20
SMALL_LIMIT = 32 * 1024 * 1024
MAX_TOTAL = 16 * 1024 ** 3
_LOCK = threading.Lock()  # immer nur eine Bereinigung gleichzeitig (Fenster und Überwachung)


class CleanError(Exception):
    """Fehler mit Meldung für den Benutzer."""


@dataclass
class Options:
    remove_auxiliaries: bool = False  # Standard aus; Auxiliaries/ bleibt sonst erhalten
    keep_preview: bool = True  # Vorschaubilder in Metadata/ behalten (Mini-Bild im Ordner)
    strip_paint: bool = False
    strip_creator: bool = False
    backup_dir: Optional[Path] = None
    backup_date_folders: bool = False
    detect_zip: bool = True
    skip_own: bool = False
    own_markers: Tuple[bytes, ...] = OWN_MARKERS
    dry_run: bool = False


@dataclass
class Result:
    source: Path
    status: str = "error"  # cleaned | skipped | error | would_clean
    message: str = ""
    output: Optional[Path] = None
    backup: Optional[Path] = None
    size_before: int = 0
    size_after: int = 0
    notes: List[str] = field(default_factory=list)
    journal_id: Optional[str] = None  # Kennung im Protokoll (für die Liste "Zuletzt bearbeitet")


@dataclass
class Findings:
    infos: Dict[str, zipfile.ZipInfo]
    meta: List[str] = field(default_factory=list)
    aux: List[str] = field(default_factory=list)
    gcode: List[str] = field(default_factory=list)
    paint: List[str] = field(default_factory=list)
    foreign_dirty: bool = False
    own: bool = False
    plates: int = 0
    has_main: bool = False


# ---------------------------------------------------------------- Hilfsfunktionen
def _key(name: str) -> str:
    return name.replace("\\", "/").lstrip("/").lower()


def _is_meta(name: str) -> bool:
    return _key(name).startswith("metadata/")


def _is_aux(name: str) -> bool:
    return _key(name).startswith("auxiliaries/")


def _is_preview(name: str) -> bool:
    """Vorschaubild in Metadata/ (bleibt bei keep_preview erhalten)."""
    k = _key(name)
    return k.startswith("metadata/") and k.endswith((".png", ".jpg", ".jpeg"))


def _is_model(name: str) -> bool:
    return _key(name).endswith(".model")


def human_size(n: int) -> str:
    if n < 1024:
        return f"{n} B"
    sep = i18n.decimal_separator()
    if n < 1024 ** 2:
        return f"{n / 1024:.1f} KB".replace(".", sep)
    return f"{n / 1024 ** 2:.1f} MB".replace(".", sep)


def reserve_unique(directory: Path, filename: str) -> Path:
    """Legt eine leere Datei mit freiem Namen an ('a.3mf', 'a (2).3mf', ...)."""
    base = Path(filename)
    stem, suffix = base.stem, base.suffix
    n = 1
    while n < 100000:
        name = filename if n == 1 else f"{stem} ({n}){suffix}"
        cand = directory / name
        try:
            fd = os.open(str(cand), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o666)
        except FileExistsError:
            n += 1
            continue
        os.close(fd)
        return cand
    raise CleanError(i18n.t("core.err.no_backup_name"))


def _out_name_for_zip(p: Path) -> str:
    name = p.name
    if name.lower().endswith(".3mf.zip"):
        return name[:-4]
    return name[:-4] + ".3mf"


# ---------------------------------------------------------------- Stream-Filter
_PAINT_RE = re.compile(
    rb"\s(?:slic3rpe:)?(?:paint_color|mmu_segmentation)\s*=\s*(?:\"[^\"]*\"|'[^']*')")
_FOREIGN_RE = re.compile(
    rb"<metadata\b[^>]*?\bname\s*=\s*[\"'](?:" + FOREIGN_NAMES + rb")[\"'][^>]*?"
    rb"(?:/>|>.*?</metadata\s*>)\s*",
    re.S | re.I,
)
_REL_RE = re.compile(rb"[ \t]*<Relationship\b[^>]*?/>[ \t]*(?:\r?\n)?")
_TARGET_RE = re.compile(rb"\bTarget\s*=\s*(?:\"([^\"]*)\"|'([^']*)')")
_EXTERNAL_RE = re.compile(rb"TargetMode\s*=\s*[\"']External[\"']", re.I)


class _PaintFilter:
    """Entfernt Farb-Attribute; schneidet nur an Tag-Grenzen ('>'), damit nichts zerteilt wird."""

    def __init__(self) -> None:
        self.carry = b""

    def feed(self, chunk: bytes) -> bytes:
        data = self.carry + chunk
        cut = data.rfind(b">") + 1
        if cut == 0:
            self.carry = data
            return b""
        self.carry = data[cut:]
        return _PAINT_RE.sub(b"", data[:cut])

    def flush(self) -> bytes:
        data, self.carry = self.carry, b""
        return _PAINT_RE.sub(b"", data)


def _strip_foreign(head: bytes) -> bytes:
    idx = head.find(b"<resources")
    if idx < 0:
        idx = len(head)
    return _FOREIGN_RE.sub(b"", head[:idx]) + head[idx:]


def _make_transform(foreign: bool, paint: bool) -> Callable:
    def run(src, dst) -> None:
        pf = _PaintFilter() if paint else None
        first = True
        while True:
            chunk = src.read(CHUNK)
            if not chunk:
                break
            if first and foreign:
                chunk = _strip_foreign(chunk)
            first = False
            dst.write(pf.feed(chunk) if pf else chunk)
        if pf:
            dst.write(pf.flush())
    return run


def _clean_rels(data: bytes, remaining: Set[str]) -> Tuple[bytes, int]:
    """Entfernt Beziehungen, deren Ziel nicht mehr im Archiv liegt. Alles andere bleibt."""
    removed = 0

    def repl(m: "re.Match[bytes]") -> bytes:
        nonlocal removed
        tag = m.group(0)
        if _EXTERNAL_RE.search(tag):
            return tag
        t = _TARGET_RE.search(tag)
        if not t:
            return tag
        raw = t.group(1) if t.group(1) is not None else t.group(2)
        target = raw.decode("utf-8", "replace").replace("\\", "/").lstrip("/")
        if target.lower() in remaining or unquote(target).lower() in remaining:
            return tag
        removed += 1
        return b""

    return _REL_RE.sub(repl, data), removed


# ---------------------------------------------------------------- Analyse
def _read_small(zf: zipfile.ZipFile, info: zipfile.ZipInfo) -> Optional[bytes]:
    if info.file_size > SMALL_LIMIT:
        return None
    with zf.open(info) as f:
        return f.read()


def _has_paint(zf: zipfile.ZipFile, info: zipfile.ZipInfo) -> bool:
    tail = b""
    with zf.open(info) as f:
        while True:
            chunk = f.read(CHUNK)
            if not chunk:
                return False
            buf = tail + chunk
            if _PAINT_RE.search(buf):
                return True
            tail = buf[-4096:]


def _foreign_dirty(zf: zipfile.ZipFile, info: zipfile.ZipInfo) -> bool:
    with zf.open(info) as f:
        head = f.read(CHUNK)
    idx = head.find(b"<resources")
    head = head[: idx if idx >= 0 else len(head)]
    return bool(_FOREIGN_RE.search(head))


def _analyze(zf: zipfile.ZipFile, opts: Options) -> Findings:
    infos: Dict[str, zipfile.ZipInfo] = {}
    for i in zf.infolist():
        infos.setdefault(i.filename, i)
    f = Findings(infos=infos)
    total = 0
    by_key: Dict[str, str] = {}
    for name, i in infos.items():
        if i.flag_bits & 0x1:
            raise CleanError(i18n.t("core.err.encrypted"))
        total += i.file_size
        k = _key(name)
        by_key[k] = name
        if k == MAIN_MODEL:
            f.has_main = True
        if _is_meta(name):
            f.meta.append(name)
        elif _is_aux(name):
            f.aux.append(name)
        if k.endswith(".gcode"):
            f.gcode.append(name)
    if total > MAX_TOTAL:
        raise CleanError(i18n.t("core.err.too_big"))
    removed = set(f.meta) | (set(f.aux) if opts.remove_auxiliaries else set())
    if opts.strip_paint:
        for name, i in infos.items():
            if name not in removed and not i.is_dir() and _is_model(name) and _has_paint(zf, i):
                f.paint.append(name)
    if opts.strip_creator and f.has_main:
        f.foreign_dirty = _foreign_dirty(zf, infos[by_key[MAIN_MODEL]])
    if SLICE_INFO in by_key:
        with zf.open(infos[by_key[SLICE_INFO]]) as fh:
            head = fh.read(65536)
        f.own = any(m in head for m in opts.own_markers)
    if MODEL_SETTINGS in by_key:
        data = _read_small(zf, infos[by_key[MODEL_SETTINGS]])
        if data:
            f.plates = len(re.findall(rb"<plate\b", data))
    return f


def _remove_set(f: Findings, opts: Options) -> Set[str]:
    """Dateien, die entfernt werden. Bei keep_preview bleiben die Bilder in Metadata/."""
    remove = set(f.meta)
    if opts.keep_preview:
        remove = {n for n in remove if not _is_preview(n)}
    if opts.remove_auxiliaries:
        remove |= set(f.aux)
    return remove


def _needs_work(f: Findings, opts: Options) -> bool:
    return bool(_remove_set(f, opts)) or bool(f.paint) or f.foreign_dirty


# ---------------------------------------------------------------- Schreiben und Prüfen
def _rewrite(src: Path, dst: Path, infos: Dict[str, zipfile.ZipInfo], remove: Set[str],
             rels_name: Optional[str], rels_new: Optional[bytes],
             transforms: Dict[str, Callable]) -> None:
    with zipfile.ZipFile(src) as zin, \
            zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED, allowZip64=True) as zout:
        for name, info in infos.items():
            if name in remove:
                continue
            zi = zipfile.ZipInfo(name, info.date_time)
            zi.external_attr = info.external_attr
            zi.create_system = info.create_system
            zi.comment = info.comment
            if info.is_dir():
                zi.compress_type = zipfile.ZIP_STORED
                zout.writestr(zi, b"")
                continue
            zi.compress_type = zipfile.ZIP_DEFLATED
            if rels_new is not None and name == rels_name:
                zout.writestr(zi, rels_new)
                continue
            zi.file_size = info.file_size  # Hinweis für ZIP64
            tf = transforms.get(name)
            with zin.open(info) as s, zout.open(zi, "w") as d:
                if tf:
                    tf(s, d)
                else:
                    shutil.copyfileobj(s, d, CHUNK)


def _verify(tmp: Path, kept: Dict[str, zipfile.ZipInfo], modified: Set[str], opts: Options) -> None:
    try:
        with zipfile.ZipFile(tmp) as z:
            bad = z.testzip()
            if bad is not None:
                raise CleanError(i18n.t("core.err.verify_entry", name=bad))
            got = {i.filename: i for i in z.infolist()}
            if set(got) != set(kept):
                raise CleanError(i18n.t("core.err.verify_list"))
            for n, i in got.items():
                if n in modified or i.is_dir():
                    continue
                e = kept[n]
                if i.CRC != e.CRC or i.file_size != e.file_size:
                    raise CleanError(i18n.t("core.err.verify_content", name=n))
            f2 = _analyze(z, opts)
    except zipfile.BadZipFile as e:
        raise CleanError(i18n.t("core.err.verify_badzip", err=e))
    if not f2.has_main:
        raise CleanError(i18n.t("core.err.verify_no_main"))
    if _needs_work(f2, opts):
        raise CleanError(i18n.t("core.err.verify_dirty"))


# ---------------------------------------------------------------- Hauptfunktion
def _skip(res: Result, why: str) -> Result:
    res.status = "skipped"
    res.message = why
    return res


def clean_file(path, opts: Options) -> Result:
    """Bereinigt eine Datei. Wirft nie; Fehler stehen in Result.status == 'error'."""
    path = Path(path)
    res = Result(source=path)
    try:
        with _LOCK:
            return _clean(path, opts, res)
    except CleanError as e:
        res.status, res.message = "error", str(e)
    except zipfile.BadZipFile as e:
        res.status, res.message = "error", i18n.t("core.err.bad_archive", err=e)
    except OSError as e:
        res.status, res.message = "error", i18n.t("core.err.file_error", err=e)
    return res


def _clean(path: Path, opts: Options, res: Result) -> Result:
    if not path.is_file():
        raise CleanError(i18n.t("core.err.no_file"))
    low = path.name.lower()
    is_zip = low.endswith(".zip")
    if not (low.endswith(".3mf") or is_zip):
        return _skip(res, i18n.t("core.skip.not_3mf"))
    if is_zip and not opts.detect_zip:
        return _skip(res, i18n.t("core.skip.zip_off"))
    st = path.stat()
    res.size_before = st.st_size
    if not zipfile.is_zipfile(path):
        raise CleanError(i18n.t("core.err.not_zip") if is_zip else i18n.t("core.err.not_3mf_zip"))
    with zipfile.ZipFile(path) as zf:
        f = _analyze(zf, opts)
    if not f.has_main:
        if is_zip:
            return _skip(res, i18n.t("core.skip.zip_no_3mf"))
        raise CleanError(i18n.t("core.err.no_main"))
    if f.gcode:
        return _skip(res, i18n.t("core.skip.gcode", name=f.gcode[0]))
    if not _needs_work(f, opts):
        return _skip(res, i18n.t("core.skip.clean"))
    if f.own:
        if opts.skip_own:
            return _skip(res, i18n.t("core.skip.own"))
        res.notes.append(i18n.t("core.note.own"))
    if f.plates > 1:
        res.notes.append(i18n.t("core.note.plates", n=f.plates))

    # --- Plan
    remove = _remove_set(f, opts)
    kept = {n: i for n, i in f.infos.items() if n not in remove}
    remaining = {_key(n) for n in kept if not n.endswith("/")}
    modified: Set[str] = set()
    rels_name = next((n for n in kept if _key(n) == RELS_NAME), None)
    rels_new: Optional[bytes] = None
    rels_removed = 0
    if rels_name:
        with zipfile.ZipFile(path) as zf:
            data = _read_small(zf, kept[rels_name])
        if data is not None:
            new, rels_removed = _clean_rels(data, remaining)
            if rels_removed:
                rels_new = new
                modified.add(rels_name)
    transforms: Dict[str, Callable] = {}
    paint_set = set(f.paint)
    for n in kept:
        foreign = opts.strip_creator and f.foreign_dirty and _key(n) == MAIN_MODEL
        paint = opts.strip_paint and n in paint_set
        if foreign or paint:
            transforms[n] = _make_transform(foreign, paint)
            modified.add(n)

    removed_meta = [n for n in f.meta if not n.endswith("/") and n in remove]
    kept_preview = [n for n in f.meta if not n.endswith("/") and n not in remove]
    n_aux = sum(1 for n in f.aux if not n.endswith("/"))
    parts: List[str] = []
    if removed_meta:
        parts.append(i18n.t("core.part.meta", n=len(removed_meta)))
    if kept_preview:
        parts.append(i18n.t("core.part.preview", n=len(kept_preview)))
    if opts.remove_auxiliaries and f.aux:
        parts.append(i18n.t("core.part.aux", n=n_aux))
    if rels_removed:
        parts.append(i18n.t("core.part.rels", n=rels_removed))
    if f.paint:
        parts.append(i18n.t("core.part.paint"))
    if any(_key(n) == MAIN_MODEL for n in transforms) and opts.strip_creator and f.foreign_dirty:
        parts.append(i18n.t("core.part.creator"))

    if opts.dry_run:
        res.status = "would_clean"
        res.message = i18n.t("core.msg.would_clean", parts=", ".join(parts))
        return res

    if not opts.backup_dir:
        raise CleanError(i18n.t("core.err.no_backup_dir"))
    backup_root = Path(opts.backup_dir)
    if opts.backup_date_folders:
        backup_root = backup_root / datetime.now().strftime("%Y-%m-%d")
    try:
        backup_root.mkdir(parents=True, exist_ok=True)
    except OSError as e:
        raise CleanError(i18n.t("core.err.backup_dir", err=e))

    created: List[Path] = []
    committed = False
    try:
        try:
            backup = reserve_unique(backup_root, path.name)
            created.append(backup)
            shutil.copy2(path, backup)
            same = filecmp.cmp(path, backup, shallow=False)
        except OSError as e:
            raise CleanError(i18n.t("core.err.backup", err=e))
        if not same:
            raise CleanError(i18n.t("core.err.backup_mismatch"))
        fd, tmp_name = tempfile.mkstemp(prefix=".3mfclean-", suffix=".tmp", dir=str(path.parent))
        os.close(fd)
        tmp = Path(tmp_name)
        created.append(tmp)
        _rewrite(path, tmp, f.infos, remove, rels_name, rels_new, transforms)
        _verify(tmp, kept, modified, opts)
        out = path
        if is_zip:
            out = reserve_unique(path.parent, _out_name_for_zip(path))
            created.append(out)
        st2 = path.stat()
        if (st2.st_size, st2.st_mtime_ns) != (st.st_size, st.st_mtime_ns):
            raise CleanError(i18n.t("core.err.changed"))
        try:
            os.utime(tmp, ns=(st.st_atime_ns, st.st_mtime_ns))
            shutil.copymode(path, tmp)
        except OSError:
            pass
        try:
            os.replace(tmp, out)
        except OSError as e:
            raise CleanError(i18n.t("core.err.replace", err=e))
        committed = True
    finally:
        if not committed:
            for p in created:
                try:
                    p.unlink()
                except OSError:
                    pass

    if is_zip:
        try:
            path.unlink()
        except OSError as e:
            res.notes.append(i18n.t("core.note.zip_delete", err=e))
    res.status = "cleaned"
    res.output, res.backup = out, backup
    res.size_after = out.stat().st_size
    res.message = i18n.t("core.msg.cleaned", parts=", ".join(parts),
                         before=human_size(res.size_before), after=human_size(res.size_after))
    if is_zip:
        res.message += i18n.t("core.msg.rezip", name=out.name)
    return res
