"""Gezeichnete Oberflaechen-Symbole statt Sonderzeichen.

Warum: Tk 8.6 hat keinen eigenen Schrift-Ersatz (Font-Fallback). Zeichen wie "⤓",
"⚙" oder "☀" fehlen in manchen Systemschriften und erscheinen dann als leeres
Kasten (Notdef). Diese Symbole werden darum mit Pillow gezeichnet und als Bild
eingebunden - so sehen sie auf Windows, macOS und Linux gleich aus.
"""
from __future__ import annotations

import math

import customtkinter as ctk
from PIL import Image, ImageDraw

_SS = 4  # Ueberabtastung fuer weiche Kanten (danach herunterskalieren)
_SRC = 2  # Quellbild doppelt so gross wie die Anzeige -> scharf auch bei HiDPI


def _rgb(color) -> tuple:
    if isinstance(color, str):
        c = color.lstrip("#")
        if len(c) == 3:
            c = "".join(ch * 2 for ch in c)
        return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))
    return tuple(int(v) for v in color[:3])


def draw_symbol(kind: str, size: int, color):
    """Zeichnet ein Symbol als RGBA-Bild der Kantenlaenge `size`."""
    r, g, b = _rgb(color)
    ink = (r, g, b, 255)
    blank = (r, g, b, 0)  # gleiche Farbe, aber unsichtbar -> kein dunkler Rand beim Verkleinern
    big = size * _SS
    img = Image.new("RGBA", (big, big), blank)
    d = ImageDraw.Draw(img)
    s = float(big)
    cx = cy = s / 2.0

    if kind == "dot":
        rad = s * 0.30
        d.ellipse((cx - rad, cy - rad, cx + rad, cy + rad), fill=ink)

    elif kind == "drop":  # Pfeil nach unten in eine Ablage
        sw = s * 0.085
        d.rectangle((cx - sw, s * 0.15, cx + sw, s * 0.58), fill=ink)
        aw = s * 0.245
        d.polygon([(cx - aw, s * 0.54), (cx + aw, s * 0.54), (cx, s * 0.80)], fill=ink)
        lw = s * 0.075
        d.rounded_rectangle((s * 0.17, s * 0.88 - lw / 2, s * 0.83, s * 0.88 + lw / 2),
                            radius=lw / 2, fill=ink)

    elif kind == "info":  # Kreis mit i
        w = max(1, int(s * 0.075))
        d.ellipse((w, w, s - w, s - w), outline=ink, width=w)
        rr = s * 0.055
        d.ellipse((cx - rr, s * 0.28 - rr, cx + rr, s * 0.28 + rr), fill=ink)
        bw = s * 0.055
        d.rectangle((cx - bw, s * 0.43, cx + bw, s * 0.72), fill=ink)

    elif kind == "gear":  # Zahnrad
        r_in, r_out = s * 0.26, s * 0.45
        tw = max(1, int(s * 0.135))
        for i in range(8):
            a = math.pi / 4 * i + math.pi / 8
            d.line((cx + r_in * math.cos(a), cy + r_in * math.sin(a),
                    cx + r_out * math.cos(a), cy + r_out * math.sin(a)), fill=ink, width=tw)
        ro = s * 0.30
        d.ellipse((cx - ro, cy - ro, cx + ro, cy + ro), fill=ink)
        rh = s * 0.115
        d.ellipse((cx - rh, cy - rh, cx + rh, cy + rh), fill=blank)  # Loch

    elif kind == "sun":
        rad = s * 0.24
        d.ellipse((cx - rad, cy - rad, cx + rad, cy + rad), fill=ink)
        rw = max(1, int(s * 0.085))
        for i in range(8):
            a = math.pi / 4 * i
            d.line((cx + s * 0.32 * math.cos(a), cy + s * 0.32 * math.sin(a),
                    cx + s * 0.46 * math.cos(a), cy + s * 0.46 * math.sin(a)), fill=ink, width=rw)

    elif kind == "moon":  # Mondsichel
        rad = s * 0.34
        d.ellipse((cx - rad, cy - rad, cx + rad, cy + rad), fill=ink)
        r2 = rad * 0.92
        ox, oy = cx + rad * 0.55, cy - rad * 0.35
        d.ellipse((ox - r2, oy - r2, ox + r2, oy + r2), fill=blank)

    elif kind == "close":  # Kreuz
        w = max(1, int(s * 0.11))
        p = s * 0.24
        d.line((p, p, s - p, s - p), fill=ink, width=w)
        d.line((s - p, p, p, s - p), fill=ink, width=w)

    else:  # unbekannt -> nichts
        return img.resize((size, size), Image.LANCZOS)

    return img.resize((size, size), Image.LANCZOS)


def image(kind: str, size: int, color, dark=None) -> ctk.CTkImage:
    """CTkImage mit gezeichnetem Symbol.

    color: Einzelfarbe (z. B. "#FF8A4C") oder (hell, dunkel)-Paar.
    """
    if isinstance(color, (tuple, list)) and len(color) == 2 and isinstance(color[0], str):
        light_c, dark_c = color
    else:
        light_c = color
        dark_c = dark if dark is not None else color
    src = int(size * _SRC)
    return ctk.CTkImage(light_image=draw_symbol(kind, src, light_c),
                        dark_image=draw_symbol(kind, src, dark_c),
                        size=(size, size))
