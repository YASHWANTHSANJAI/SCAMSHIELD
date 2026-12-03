"""
theme.py - The nanotech-suit look for ScamShield.

This is the same iconic theme used across all of Yashwanth's projects
(SeniorConnect, BookCycle, ...): seven "suit" colour presets, an optional
custom accent colour, four display fonts, three corner shapes, three motion
speeds and four animated header backgrounds.

Older eyes still come first: strong contrast, large type, and the verdict
colours (red / amber / green) are the same in every theme so they are always
easy to recognise. A High Contrast theme is kept for low-vision users.
"""

import sys
import tkinter.font as tkfont
from pathlib import Path

FONT_DIR = Path(__file__).resolve().parent.parent / "assets" / "fonts"


# ------------------------------------------------------------ colour helpers
def mix(c1, c2, t):
    """Blend two hex colours (t=0 gives c1, t=1 gives c2)."""
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(a, b))


def _lin(v):
    v /= 255
    return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4


def luminance(hex_color):
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)


def readable_on(hex_color):
    """Black or white text, whichever is easier to read on this colour."""
    return "#0B0D10" if luminance(hex_color) > 0.4 else "#FFFFFF"


# ------------------------------------------------------------ the suits
# Same presets as the SeniorConnect web app.
SUITS = {
    "mark-85": {
        "name": "Mark 85", "tag": "Nano red & gold",
        "bg": "#0a0506", "bg2": "#1c0a0d", "surface": "#170c0f",
        "primary": "#ff4d5e", "secondary": "#ffc14d", "tertiary": "#ffd98a",
        "text": "#fff1ec", "muted": "#bb9a93", "on_primary": "#1a0306",
    },
    "nano-arc": {
        "name": "Nano Arc", "tag": "Reactor blue",
        "bg": "#030913", "bg2": "#06192d", "surface": "#0a1626",
        "primary": "#3fd8ff", "secondary": "#8b7bff", "tertiary": "#ffc861",
        "text": "#e8f4ff", "muted": "#8aa2bf", "on_primary": "#021320",
    },
    "bleeding-edge": {
        "name": "Bleeding Edge", "tag": "Black & gold",
        "bg": "#050505", "bg2": "#17130a", "surface": "#121110",
        "primary": "#ffcf5c", "secondary": "#ff6a3d", "tertiary": "#ffe9a8",
        "text": "#f7f2e6", "muted": "#a59c88", "on_primary": "#1a1203",
    },
    "rescue": {
        "name": "Rescue", "tag": "Violet & silver",
        "bg": "#07060f", "bg2": "#15102b", "surface": "#110f20",
        "primary": "#9b87ff", "secondary": "#cfd8e8", "tertiary": "#ffb8e1",
        "text": "#f1efff", "muted": "#9c97ba", "on_primary": "#0c0820",
    },
    "vibranium": {
        "name": "Vibranium", "tag": "Wakandan purple",
        "bg": "#05030a", "bg2": "#140a26", "surface": "#0f0a1a",
        "primary": "#b973ff", "secondary": "#3fe0c0", "tertiary": "#e3c3ff",
        "text": "#f3ecff", "muted": "#a194ba", "on_primary": "#12041f",
    },
    "stealth": {
        "name": "Stealth", "tag": "Monochrome",
        "bg": "#060708", "bg2": "#121418", "surface": "#101215",
        "primary": "#e9eef5", "secondary": "#7f8ea3", "tertiary": "#c9d2de",
        "text": "#f1f4f8", "muted": "#8b95a3", "on_primary": "#0b0d10",
    },
    "liquid-silver": {
        "name": "Liquid Silver", "tag": "Light mode",
        "bg": "#edf1f7", "bg2": "#d9e2f0", "surface": "#ffffff",
        "primary": "#0a66ff", "secondary": "#e8344e", "tertiary": "#b7791f",
        "text": "#0d1726", "muted": "#56667e", "on_primary": "#ffffff", "light": True,
    },
    # Accessibility theme: maximum contrast for low vision.
    "contrast": {
        "name": "High Contrast", "tag": "Low vision",
        "bg": "#000000", "bg2": "#1a1a00", "surface": "#0b0b0b",
        "primary": "#ffe600", "secondary": "#00e5ff", "tertiary": "#fff27a",
        "text": "#ffffff", "muted": "#fff27a", "on_primary": "#000000",
    },
}
THEME_ORDER = ["mark-85", "nano-arc", "bleeding-edge", "rescue", "vibranium", "stealth",
               "liquid-silver", "contrast"]
DEFAULT_THEME = "mark-85"

# Old v3.0 theme names -> nearest suit, so existing users keep a sensible look.
LEGACY_THEMES = {"royal": "mark-85", "saffron": "mark-85", "peacock": "mark-85",
                 "lotus": "mark-85", "night": "mark-85", "contrast": "contrast"}

# Quick-pick accent colours (any colour can also be chosen).
ACCENT_CHOICES = ["#ff4d5e", "#ffc14d", "#3fd8ff", "#9b87ff", "#b973ff", "#3fe0c0", "#ff8a3d", "#4ade80"]

# ------------------------------------------------------------ look options
# font key: (label, family, note). "clear" is the original easy-to-read system font.
FONTS = {
    "clear": ("Clear", None, "Easiest"),
    "rajdhani": ("Rajdhani", "Rajdhani", "Tech"),
    "orbitron": ("Orbitron", "Orbitron", "Futuristic"),
    "exo": ("Exo 2", "Exo 2", "Sleek"),
    "grotesk": ("Space Grotesk", "Space Grotesk", "Modern"),
}
FONT_ORDER = ["clear", "rajdhani", "orbitron", "exo", "grotesk"]
SHAPES = {"fluid": 22, "balanced": 14, "sharp": 5}          # corner radius for big cards
MOTIONS = {"full": 1.0, "calm": 0.45, "off": 0.0}           # animation speed
BACKGROUNDS = ["particles", "aurora", "grid", "none"]

# Verdict colours: bold banner + soft background for the result card
VERDICT = {
    "SCAM": {"banner": "#D32F2F", "ink": "#FFFFFF", "soft": "#FDECEC", "soft_dark": "#3A1518"},
    "SUSPICIOUS": {"banner": "#F5A000", "ink": "#231400", "soft": "#FFF5DD", "soft_dark": "#3A2A0C"},
    "SAFE": {"banner": "#2E7D32", "ink": "#FFFFFF", "soft": "#E8F5EA", "soft_dark": "#10301A"},
}

TEXT_SIZES = {"m": 16, "l": 19, "xl": 22, "xxl": 26}


def build_theme(suit_key, accent=None):
    """Turn a suit (plus optional custom accent) into the colour set the app uses."""
    s = SUITS.get(suit_key) or SUITS[DEFAULT_THEME]
    light = bool(s.get("light"))
    white, black = "#FFFFFF", "#000000"
    primary = accent if (accent and len(accent) == 7 and accent.startswith("#")) else s["primary"]
    on_primary = readable_on(primary) if primary != s["primary"] else s["on_primary"]
    secondary = s["secondary"]
    if light:
        surface2 = mix(s["surface"], s["bg2"], 0.45)
        border = mix(s["bg2"], s["text"], 0.16)
        hover = mix(primary, black, 0.14)
        sec_hover = mix(secondary, black, 0.14)
        header = (mix(s["text"], primary, 0.18), mix(primary, s["text"], 0.12))
        header_ink = white
    else:
        surface2 = mix(s["surface"], s["text"], 0.07)
        border = mix(s["surface"], s["text"], 0.20)
        hover = mix(primary, white, 0.16)
        sec_hover = mix(secondary, white, 0.16)
        header = (s["bg2"], mix(s["bg2"], primary, 0.34))
        header_ink = s["text"]
    return {
        "key": suit_key, "name": s["name"], "tag": s["tag"], "mode": "light" if light else "dark",
        "bg": s["bg"], "bg2": s["bg2"], "surface": s["surface"], "surface2": surface2,
        "input": mix(s["bg"], s["surface"], 0.55) if not light else mix(s["surface"], s["bg"], 0.35),
        "ink": s["text"], "muted": s["muted"], "border": border,
        "primary": primary, "primary_hover": hover, "on_primary": on_primary,
        "accent": secondary, "accent_hover": sec_hover, "on_accent": readable_on(secondary),
        "tertiary": s["tertiary"],
        "header": header, "header_ink": header_ink,
        "swatch": [s["bg"], primary, secondary],
    }


# Ready-made themes with their default accent (used by the theme picker).
THEMES = {k: build_theme(k) for k in THEME_ORDER}


def get_theme(name, accent=None):
    if name in LEGACY_THEMES and name not in SUITS:
        name = LEGACY_THEMES[name]
    if name not in SUITS:
        name = DEFAULT_THEME
    return build_theme(name, accent)


def verdict_soft(verdict, theme):
    v = VERDICT[verdict]
    return v["soft_dark"] if theme["mode"] == "dark" else v["soft"]


# ------------------------------------------------------------ fonts
# Nirmala UI ships with Windows and covers every Indian script
_FONT_CHOICES = ["Nirmala UI", "Noto Sans", "Segoe UI", "Helvetica", "Arial"]
_clear = None
_loaded = False


def load_bundled_fonts():
    """Make the bundled display fonts usable (Windows: private, no install needed)."""
    global _loaded
    if _loaded:
        return
    _loaded = True
    if sys.platform != "win32":
        return
    try:
        import ctypes
        add = ctypes.windll.gdi32.AddFontResourceExW
        for f in FONT_DIR.glob("*.ttf"):
            add(str(f), 0x10, 0)          # FR_PRIVATE: only this app can see them
    except Exception:
        pass


def _available():
    try:
        return set(tkfont.families())
    except Exception:
        return set()


def font_family(choice="clear"):
    """Family name to use for the chosen font; falls back to the easy system font."""
    global _clear
    if _clear is None:
        avail = _available()
        _clear = next((f for f in _FONT_CHOICES if f in avail), "Arial")
    fam = (FONTS.get(choice) or FONTS["clear"])[1]
    if fam and fam in _available():
        return fam
    return _clear
