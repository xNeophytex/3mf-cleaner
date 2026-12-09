"""Farben und Schriften (siehe Design-Entwurf). Farbpaare sind (hell, dunkel)."""
from __future__ import annotations

import sys

import customtkinter as ctk

BG = ("#F6F7F9", "#16181D")
CARD = ("#FFFFFF", "#1D2027")
DROP = ("#FBFBFD", "#1A1D23")
LINE = ("#DCDFE6", "#2A2E37")
BTN = ("#ECEEF3", "#252932")
BTN_H = ("#E1E4EB", "#2D323D")
BTN_B = ("#CDD2DC", "#343944")
FG = ("#1B1E24", "#E6E8EC")
MUT = ("#5B6472", "#9BA3B0")
OK = ("#15803D", "#5FD38D")
ERR = ("#B42318", "#FF8A80")
ACC_TXT = ("#C2410C", "#FF8A4C")
ACC_SOFT = ("#FFE9DD", "#33261F")
ACC_LINE = ("#FFC9AB", "#7A4426")
OFF = ("#9AA3B2", "#4B5160")
ACC = "#FF8A4C"
ACC_H = "#FF9C66"
ON_ACC = "#1A1208"

FAMILY = "Segoe UI" if sys.platform == "win32" else None


def font(size: int = 14, bold: bool = False) -> ctk.CTkFont:
    return ctk.CTkFont(family=FAMILY, size=size, weight="bold" if bold else "normal")


def apply_theme(name: str) -> None:
    ctk.set_appearance_mode({"dark": "dark", "light": "light"}.get(name, "system"))
