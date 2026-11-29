"""
theme.py - Colour themes and fonts for ScamShield.

Designed for older eyes: strong contrast, large type, calm backgrounds,
and one bright colour for the most important action. The verdict colours
(red / amber / green) are the same in every theme so they are always
easy to recognise.
"""

import tkinter.font as tkfont

THEMES = {
    "royal": {
        "mode": "light",
        "bg": "#EEF2FB", "surface": "#FFFFFF", "surface2": "#F4F7FE", "input": "#FAFBFF",
        "ink": "#14213D", "muted": "#56627F", "border": "#D6DEF0",
        "primary": "#1D3FA6", "primary_hover": "#15318A", "on_primary": "#FFFFFF",
        "accent": "#F2A922", "accent_hover": "#D99012", "on_accent": "#2A1A00",
        "header": ("#17338C", "#3B74E6"), "header_ink": "#FFFFFF",
        "swatch": ["#1D3FA6", "#F2A922", "#EEF2FB"],
    },
    "saffron": {
        "mode": "light",
        "bg": "#FFF5EA", "surface": "#FFFFFF", "surface2": "#FFF0DF", "input": "#FFFCF8",
        "ink": "#3A1708", "muted": "#7C5640", "border": "#F1D7BC",
        "primary": "#A8321A", "primary_hover": "#8C2612", "on_primary": "#FFFFFF",
        "accent": "#F28C1E", "accent_hover": "#DB7A10", "on_accent": "#2B1300",
        "header": ("#9A2A12", "#F39A1E"), "header_ink": "#FFFFFF",
        "swatch": ["#A8321A", "#F28C1E", "#FFF5EA"],
    },
    "peacock": {
        "mode": "light",
        "bg": "#EAF6F5", "surface": "#FFFFFF", "surface2": "#EEF8F7", "input": "#FBFEFE",
        "ink": "#0A2C31", "muted": "#4C6A6E", "border": "#CBE5E2",
        "primary": "#0E6F68", "primary_hover": "#0A5A54", "on_primary": "#FFFFFF",
        "accent": "#7A3FE4", "accent_hover": "#6630CC", "on_accent": "#FFFFFF",
        "header": ("#0B5F5A", "#2D62D8"), "header_ink": "#FFFFFF",
        "swatch": ["#0E6F68", "#7A3FE4", "#EAF6F5"],
    },
    "lotus": {
        "mode": "light",
        "bg": "#FCEFF4", "surface": "#FFFFFF", "surface2": "#FDF2F7", "input": "#FFFCFD",
        "ink": "#3A0A23", "muted": "#7A4A62", "border": "#F2D2E0",
        "primary": "#A3195B", "primary_hover": "#87124A", "on_primary": "#FFFFFF",
        "accent": "#E9A21F", "accent_hover": "#CF8B12", "on_accent": "#2B1800",
        "header": ("#8E1450", "#E0559A"), "header_ink": "#FFFFFF",
        "swatch": ["#A3195B", "#E9A21F", "#FCEFF4"],
    },
    "night": {
        "mode": "dark",
        "bg": "#0E1322", "surface": "#18203A", "surface2": "#1E2846", "input": "#121A30",
        "ink": "#F2F5FF", "muted": "#A9B4D0", "border": "#2B3657",
        "primary": "#5B8CFF", "primary_hover": "#4877EA", "on_primary": "#0A1022",
        "accent": "#FFC54D", "accent_hover": "#F0B32F", "on_accent": "#231700",
        "header": ("#1B2852", "#4A2C7A"), "header_ink": "#FFFFFF",
        "swatch": ["#18203A", "#5B8CFF", "#FFC54D"],
    },
    "contrast": {
        "mode": "dark",
        "bg": "#000000", "surface": "#0B0B0B", "surface2": "#151515", "input": "#000000",
        "ink": "#FFFFFF", "muted": "#FFF27A", "border": "#FFE600",
        "primary": "#FFE600", "primary_hover": "#FFF06A", "on_primary": "#000000",
        "accent": "#00E5FF", "accent_hover": "#5CF0FF", "on_accent": "#000000",
        "header": ("#000000", "#1A1A00"), "header_ink": "#FFE600",
        "swatch": ["#000000", "#FFE600", "#00E5FF"],
    },
}
THEME_ORDER = ["royal", "saffron", "peacock", "lotus", "night", "contrast"]

# Verdict colours: bold banner + soft background for the result card
VERDICT = {
    "SCAM": {"banner": "#D32F2F", "ink": "#FFFFFF", "soft": "#FDECEC", "soft_dark": "#3A1518"},
    "SUSPICIOUS": {"banner": "#F5A000", "ink": "#231400", "soft": "#FFF5DD", "soft_dark": "#3A2A0C"},
    "SAFE": {"banner": "#2E7D32", "ink": "#FFFFFF", "soft": "#E8F5EA", "soft_dark": "#10301A"},
}

TEXT_SIZES = {"m": 16, "l": 19, "xl": 22, "xxl": 26}

# Nirmala UI ships with Windows and covers every Indian script
_FONT_CHOICES = ["Nirmala UI", "Noto Sans", "Segoe UI", "Helvetica", "Arial"]
_family = None


def font_family():
    global _family
    if _family is None:
        try:
            available = set(tkfont.families())
        except Exception:
            available = set()
        _family = next((f for f in _FONT_CHOICES if f in available), "Arial")
    return _family


def get_theme(name):
    return THEMES.get(name, THEMES["royal"])


def verdict_soft(verdict, theme):
    v = VERDICT[verdict]
    return v["soft_dark"] if theme["mode"] == "dark" else v["soft"]


def mix(c1, c2, t):
    """Blend two hex colours (t=0 gives c1, t=1 gives c2)."""
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(a, b))
