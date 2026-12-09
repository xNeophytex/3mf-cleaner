"""Programm-Symbol: orangefarbenes Quadrat mit einer 3 (Tray, Fenster, .exe)."""
from __future__ import annotations


def make_icon_image(size: int = 64):
    from PIL import Image, ImageDraw, ImageFont

    k = size / 64.0
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((4 * k, 4 * k, 60 * k, 60 * k), radius=16 * k, fill=(255, 138, 76, 255))
    try:
        f = ImageFont.load_default(size=max(8, int(38 * k)))
    except TypeError:
        f = ImageFont.load_default()
    try:
        d.text((32 * k, 33 * k), "3", font=f, fill=(26, 18, 8, 255), anchor="mm")
    except (ValueError, OSError):
        d.text((24 * k, 18 * k), "3", font=f, fill=(26, 18, 8, 255))
    return img


def save_ico(path) -> None:
    """Schreibt eine .ico-Datei mit mehreren Größen (für die .exe und den Installer)."""
    sizes = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    make_icon_image(256).save(str(path), format="ICO", sizes=sizes)
