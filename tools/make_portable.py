"""Packt den fertigen Programmordner als portable ZIP bzw. TAR.GZ (mit portable.txt).

Mit der Datei portable.txt neben dem Programm speichert 3MF Cleaner Einstellungen, Protokoll und
Sicherungen im Programmordner statt im Benutzerprofil (siehe threemf_cleaner/paths.py).
Windows bekommt eine ZIP, Linux eine TAR.GZ; der Inhalt ist identisch.
"""
import io
import tarfile
import zipfile
from pathlib import Path

PORTABLE_TEXT = """3MF Cleaner - portable Version / portable version

Diese Datei schaltet den portablen Modus ein. Einstellungen, Protokoll und Sicherungen
liegen dann im Ordner "Daten" bzw. "Sicherung" neben dem Programm. Zum Entfernen genügt es,
den ganzen Ordner zu löschen. Wird diese Datei gelöscht, arbeitet das Programm wieder normal
(Einstellungen im Benutzerprofil, Sicherungen unter Dokumente).

This file switches on portable mode. Settings, log and backups are then kept in the folders
"Daten" and "Sicherung" next to the program. Delete the whole folder to remove everything.
"""


def make_portable(app_dir: Path, out_zip: Path) -> Path:
    """app_dir: fertiger Programmordner (z. B. dist/3MF Cleaner). Gibt den Pfad der ZIP zurück."""
    app_dir, out_zip = Path(app_dir), Path(out_zip)
    if not app_dir.is_dir():
        raise FileNotFoundError(f"Programmordner nicht gefunden: {app_dir}")
    top = app_dir.name
    out_zip.parent.mkdir(parents=True, exist_ok=True)
    if out_zip.exists():
        out_zip.unlink()
    with zipfile.ZipFile(out_zip, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(app_dir.rglob("*")):
            if p.is_file() and p.name != "portable.txt":
                z.write(p, f"{top}/{p.relative_to(app_dir).as_posix()}")
        z.writestr(f"{top}/portable.txt", PORTABLE_TEXT)
    return out_zip


def make_tar_gz(app_dir: Path, out_tar: Path) -> Path:
    """Wie make_portable, aber als TAR.GZ (für Linux). Gibt den Pfad der TAR.GZ zurück."""
    app_dir, out_tar = Path(app_dir), Path(out_tar)
    if not app_dir.is_dir():
        raise FileNotFoundError(f"Programmordner nicht gefunden: {app_dir}")
    top = app_dir.name
    out_tar.parent.mkdir(parents=True, exist_ok=True)
    if out_tar.exists():
        out_tar.unlink()
    data = PORTABLE_TEXT.encode("utf-8")
    with tarfile.open(out_tar, "w:gz") as tar:
        for p in sorted(app_dir.rglob("*")):
            if p.is_file() and p.name != "portable.txt":
                tar.add(p, arcname=f"{top}/{p.relative_to(app_dir).as_posix()}")
        info = tarfile.TarInfo(f"{top}/portable.txt")
        info.size = len(data)
        info.mode = 0o644
        tar.addfile(info, io.BytesIO(data))
    return out_tar
