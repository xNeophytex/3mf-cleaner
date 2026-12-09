"""Schreibt das Programm-Symbol als .ico-Datei und als .iconset-Ordner (für build.py).

Aufruf:  python tools/make_icon.py [Zieldatei]     (Standard: build/app.ico)
"""
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from threemf_cleaner.icon import make_icon_image, save_ico  # noqa: E402

# Von macOS ("iconutil") erwartete Dateinamen und Größen
ICONSET = {
    "icon_16x16.png": 16, "icon_16x16@2x.png": 32,
    "icon_32x32.png": 32, "icon_32x32@2x.png": 64,
    "icon_128x128.png": 128, "icon_128x128@2x.png": 256,
    "icon_256x256.png": 256, "icon_256x256@2x.png": 512,
    "icon_512x512.png": 512, "icon_512x512@2x.png": 1024,
}


def save_iconset(target) -> Path:
    """Ordner "*.iconset" mit PNG-Dateien schreiben (macOS: iconutil macht daraus eine .icns)."""
    target = Path(target)
    if target.exists():
        shutil.rmtree(target)
    target.mkdir(parents=True)
    for name, size in ICONSET.items():
        make_icon_image(size).save(target / name, format="PNG")
    return target


def main(argv=None) -> Path:
    argv = sys.argv[1:] if argv is None else argv
    target = Path(argv[0]) if argv else ROOT / "build" / "app.ico"
    target.parent.mkdir(parents=True, exist_ok=True)
    save_ico(target)
    return target


if __name__ == "__main__":
    print(main())
