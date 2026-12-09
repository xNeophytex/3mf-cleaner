"""Baut 3MF Cleaner als Programmordner (PyInstaller) und passendes Paket je System.

Aufruf:
    Windows:  build.bat           (oder: py -3 tools\\build.py)
    Linux:    python3 tools/build.py
    macOS:    python3 tools/build.py

Ergebnis im Ordner dist\\:
    Windows:  3MF Cleaner\\   ·   3MF-Cleaner-<Version>-portable.zip
                                 ·   3MF-Cleaner-<Version>-Setup.exe  (nur mit Inno Setup 6)
    Linux:    3MF Cleaner\\   ·   3MF-Cleaner-<Version>-portable.tar.gz
    macOS:    3MF Cleaner.app    ·   3MF-Cleaner-<Version>.dmg

PyInstaller baut immer nur für das laufende System. Alle drei Systeme entstehen
automatisch über GitHub Actions (siehe .github/workflows/release.yml).

Optionen:  --no-install      keine Pakete installieren (pip)
           --skip-installer  Windows-Installer nicht bauen
"""
import argparse
import importlib.util
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import List, Optional, Tuple

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import make_icon  # noqa: E402
import make_portable  # noqa: E402
import make_version_info  # noqa: E402
from threemf_cleaner import APP_NAME, __version__  # noqa: E402

BUILD = ROOT / "build"
DIST = ROOT / "dist"


def find_iscc() -> Optional[str]:
    """Sucht den Inno-Setup-Compiler."""
    found = shutil.which("ISCC") or shutil.which("iscc")
    if found:
        return found
    bases = [os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles")]
    local = os.environ.get("LOCALAPPDATA")
    if local:
        bases.append(os.path.join(local, "Programs"))
    for base in bases:
        if base:
            cand = Path(base) / "Inno Setup 6" / "ISCC.exe"
            if cand.is_file():
                return str(cand)
    return None


def pyinstaller_command(icon: Optional[Path], version_file: Optional[Path]) -> List[str]:
    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onedir", "--windowed",
           "--name", APP_NAME, "--distpath", str(DIST), "--workpath", str(BUILD / "pyinstaller"),
           "--specpath", str(BUILD), "--paths", str(ROOT), "--collect-data", "customtkinter"]
    if importlib.util.find_spec("tkinterdnd2"):
        cmd += ["--collect-all", "tkinterdnd2"]
    # integration/ wählt sein System-Modul per importlib -> PyInstaller erkennt das
    # nicht von selbst und muss die Datei als "hidden import" mitnehmen.
    if sys.platform == "win32":
        cmd += ["--hidden-import", "pystray._win32",
                "--hidden-import", "watchdog.observers.read_directory_changes",
                "--hidden-import", "watchdog.observers.winapi",
                "--hidden-import", "threemf_cleaner.integration.windows"]
    elif sys.platform == "darwin":
        cmd += ["--hidden-import", "pystray._darwin",
                "--hidden-import", "watchdog.observers.fsevents",
                "--hidden-import", "threemf_cleaner.integration.macos"]
    elif sys.platform.startswith("linux"):
        cmd += ["--hidden-import", "pystray._xorg",
                "--hidden-import", "pystray._gtk",
                "--hidden-import", "threemf_cleaner.integration.linux"]
    if icon:
        cmd += ["--icon", str(icon)]
    if version_file:
        cmd += ["--version-file", str(version_file)]
    cmd.append(str(ROOT / "cleaner.py"))
    return cmd


def make_icns() -> Optional[Path]:
    """Unter macOS aus einer .iconset-Vorlage eine .icns erzeugen (Werkzeug "iconutil")."""
    iconset = BUILD / "app.iconset"
    icns = BUILD / "app.icns"
    make_icon.save_iconset(iconset)
    try:
        subprocess.check_call(["iconutil", "-c", "icns", str(iconset), "-o", str(icns)])
    except (OSError, subprocess.CalledProcessError) as e:  # noqa: BLE001
        print(f"Hinweis: .icns konnte nicht erzeugt werden ({e}); es wird ohne Symbol gebaut.")
        return None
    return icns


def prepare_icon_and_version() -> Tuple[Optional[Path], Optional[Path]]:
    """Symbol (und unter Windows die Versionsangaben) passend zum System erzeugen."""
    if sys.platform == "win32":
        return (make_icon.main([str(BUILD / "app.ico")]),
                make_version_info.main([str(BUILD / "version_info.txt")]))
    if sys.platform == "darwin":
        return make_icns(), None
    return None, None  # Linux: PyInstaller nutzt hier kein --icon


def make_dmg(app_bundle: Path, out_dmg: Path) -> Path:
    """Unter macOS aus dem .app-Bündel ein .dmg bauen."""
    out_dmg.parent.mkdir(parents=True, exist_ok=True)
    if out_dmg.exists():
        out_dmg.unlink()
    subprocess.check_call(["hdiutil", "create", "-volname", APP_NAME, "-srcfolder", str(app_bundle),
                           "-ov", "-format", "UDZO", str(out_dmg)])
    return out_dmg


def _copy_docs(target: Path) -> None:
    """README und Lizenz mit ins Paket legen (falls vorhanden)."""
    for name in ("README.md", "LICENSE"):
        if (ROOT / name).is_file():
            target.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / name, target / name)


def _package_windows(app_dir: Path, skip_installer: bool) -> int:
    print("== Portable ZIP ==")
    print(make_portable.make_portable(app_dir, DIST / f"3MF-Cleaner-{__version__}-portable.zip"))
    if skip_installer:
        return 0
    iscc = find_iscc()
    if not iscc:
        print("Hinweis: Inno Setup 6 wurde nicht gefunden, der Installer wurde nicht gebaut.\n"
              "Installieren: https://jrsoftware.org/isinfo.php  (danach build.bat erneut starten)")
        return 0
    print("== Installer (Inno Setup) ==")
    subprocess.check_call([iscc, f"/DMyAppVersion={__version__}", str(ROOT / "installer" / "setup.iss")])
    print(DIST / f"3MF-Cleaner-{__version__}-Setup.exe")
    return 0


def _package_linux(app_dir: Path) -> int:
    print("== Portable TAR.GZ ==")
    print(make_portable.make_tar_gz(app_dir, DIST / f"3MF-Cleaner-{__version__}-portable.tar.gz"))
    print("Hinweis: Einträge im Anwendungsmenü und im Dateimanager schaltet man im Programm unter\n"
          "         Einstellungen → Explorer ein; die passenden .desktop-Dateien werden dort abgelegt.")
    return 0


def _package_macos() -> int:
    bundle = DIST / f"{APP_NAME}.app"
    source = bundle if bundle.is_dir() else DIST / APP_NAME
    if not source.is_dir():
        print(f"Hinweis: kein macOS-Bündel gefunden ({bundle}); es wird kein .dmg gebaut.")
        return 1
    _copy_docs(source / "Contents" / "Resources" if source is bundle else source)
    print("== .dmg ==")
    print(make_dmg(source, DIST / f"3MF-Cleaner-{__version__}.dmg"))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="3MF Cleaner bauen")
    ap.add_argument("--no-install", action="store_true", help="keine Pakete installieren")
    ap.add_argument("--skip-installer", action="store_true", help="Windows-Installer nicht bauen")
    args = ap.parse_args(argv)

    if not args.no_install:
        print("== Pakete installieren (pip) ==")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", str(ROOT / "requirements.txt"),
                               "pyinstaller"])
    print("== Symbol und Versionsangaben ==")
    icon, version_file = prepare_icon_and_version()
    print("== Programm bauen (PyInstaller) ==")
    subprocess.check_call(pyinstaller_command(icon, version_file), cwd=str(ROOT))
    if sys.platform == "darwin":
        return _package_macos()
    app_dir = DIST / APP_NAME
    _copy_docs(app_dir)
    if sys.platform == "win32":
        return _package_windows(app_dir, args.skip_installer)
    return _package_linux(app_dir)


if __name__ == "__main__":
    sys.exit(main())
