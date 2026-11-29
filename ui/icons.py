"""
icons.py - Crisp icons drawn in code, so the app needs no image files
and looks sharp at any size and in any colour.

Every icon is drawn on a 100x100 grid at 4x resolution, then scaled down
for smooth edges.
"""

from functools import lru_cache

from PIL import Image, ImageDraw

try:
    import customtkinter as ctk
except ImportError:  # allows testing without the GUI library
    ctk = None

SS = 4  # supersampling


def _canvas(size):
    s = size * SS
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    return img, ImageDraw.Draw(img), s / 100.0


def _p(k, *pts):
    return [v * k for v in pts]


def _mic(d, k, c):
    d.rounded_rectangle(_p(k, 36, 10, 64, 62), radius=14 * k, fill=c)
    d.arc(_p(k, 24, 32, 76, 76), 0, 180, fill=c, width=int(7 * k))
    d.line(_p(k, 50, 76, 50, 90), fill=c, width=int(7 * k))
    d.line(_p(k, 34, 90, 66, 90), fill=c, width=int(7 * k))


def _stop(d, k, c):
    d.rounded_rectangle(_p(k, 24, 24, 76, 76), radius=10 * k, fill=c)


def _clipboard(d, k, c):
    w = int(7 * k)
    d.rounded_rectangle(_p(k, 20, 16, 80, 92), radius=10 * k, outline=c, width=w)
    d.rounded_rectangle(_p(k, 36, 8, 64, 26), radius=6 * k, fill=c)
    for y in (46, 62, 76):
        d.line(_p(k, 34, y, 66 if y != 76 else 54, y), fill=c, width=w)


def _clear(d, k, c):
    w = int(9 * k)
    d.line(_p(k, 26, 26, 74, 74), fill=c, width=w)
    d.line(_p(k, 74, 26, 26, 74), fill=c, width=w)


def _shield(d, k, c, inner=None):
    pts = [(50, 6), (86, 18), (84, 52), (72, 74), (50, 94), (28, 74), (16, 52), (14, 18)]
    d.polygon([(x * k, y * k) for x, y in pts], fill=c)
    if inner:
        d.line(_p(k, 32, 50, 45, 63, 70, 36), fill=inner, width=int(9 * k), joint="curve")


def _speaker(d, k, c):
    d.polygon([(x * k, y * k) for x, y in [(12, 38), (30, 38), (52, 18), (52, 82), (30, 62), (12, 62)]], fill=c)
    w = int(7 * k)
    d.arc(_p(k, 46, 30, 74, 70), -50, 50, fill=c, width=w)
    d.arc(_p(k, 46, 16, 92, 84), -50, 50, fill=c, width=w)


def _family(d, k, c):
    d.ellipse(_p(k, 18, 14, 42, 38), fill=c)
    d.pieslice(_p(k, 8, 42, 52, 96), 180, 360, fill=c)
    d.ellipse(_p(k, 58, 26, 78, 46), fill=c)
    d.pieslice(_p(k, 50, 50, 88, 98), 180, 360, fill=c)


def _phone(d, k, c):
    # classic handset: thick curve with an ear piece and a mouth piece
    d.arc(_p(k, 18, -2, 102, 82), 92, 178, fill=c, width=int(15 * k))
    d.rounded_rectangle(_p(k, 8, 20, 32, 50), radius=8 * k, fill=c)
    d.rounded_rectangle(_p(k, 50, 68, 80, 92), radius=8 * k, fill=c)


def _clock(d, k, c):
    w = int(8 * k)
    d.ellipse(_p(k, 10, 10, 90, 90), outline=c, width=w)
    d.line(_p(k, 50, 50, 50, 26), fill=c, width=w)
    d.line(_p(k, 50, 50, 68, 60), fill=c, width=w)


def _gear(d, k, c):
    import math
    pts = []
    for i in range(16):
        r = 44 if i % 2 == 0 else 32
        a = math.pi * 2 * i / 16
        for da in (-0.13, 0.13):
            pts.append((50 + r * math.cos(a + da), 50 + r * math.sin(a + da)))
    d.polygon([(x * k, y * k) for x, y in pts], fill=c)
    d.ellipse(_p(k, 36, 36, 64, 64), fill=(0, 0, 0, 0))


def _globe(d, k, c):
    w = int(6 * k)
    d.ellipse(_p(k, 10, 10, 90, 90), outline=c, width=w)
    d.ellipse(_p(k, 32, 10, 68, 90), outline=c, width=w)
    d.line(_p(k, 10, 50, 90, 50), fill=c, width=w)
    d.line(_p(k, 16, 30, 84, 30), fill=c, width=w)
    d.line(_p(k, 16, 70, 84, 70), fill=c, width=w)


def _octagon(d, k, c, inner=None):
    import math
    pts = [(50 + 46 * math.cos(math.pi / 8 + i * math.pi / 4), 50 + 46 * math.sin(math.pi / 8 + i * math.pi / 4))
           for i in range(8)]
    d.polygon([(x * k, y * k) for x, y in pts], fill=c)
    ic = inner or (255, 255, 255, 255)
    d.line(_p(k, 34, 34, 66, 66), fill=ic, width=int(11 * k))
    d.line(_p(k, 66, 34, 34, 66), fill=ic, width=int(11 * k))


def _triangle(d, k, c, inner=None):
    d.polygon([(x * k, y * k) for x, y in [(50, 6), (96, 90), (4, 90)]], fill=c)
    ic = inner or (255, 255, 255, 255)
    d.rounded_rectangle(_p(k, 44, 32, 56, 66), radius=5 * k, fill=ic)
    d.ellipse(_p(k, 43, 72, 57, 86), fill=ic)


def _okcircle(d, k, c, inner=None):
    d.ellipse(_p(k, 4, 4, 96, 96), fill=c)
    ic = inner or (255, 255, 255, 255)
    d.line(_p(k, 26, 52, 43, 69, 74, 34), fill=ic, width=int(11 * k), joint="curve")


def _check(d, k, c):
    d.line(_p(k, 16, 52, 40, 76, 86, 26), fill=c, width=int(12 * k), joint="curve")


def _dot(d, k, c):
    d.ellipse(_p(k, 24, 24, 76, 76), fill=c)


def _thumbs(d, k, c):
    d.rounded_rectangle(_p(k, 8, 44, 28, 92), radius=5 * k, fill=c)
    d.polygon([(x * k, y * k) for x, y in [(32, 46), (52, 12), (62, 16), (58, 42), (88, 42), (92, 50), (82, 90), (32, 90)]], fill=c)


def _report(d, k, c):
    d.rounded_rectangle(_p(k, 16, 8, 24, 94), radius=3 * k, fill=c)
    d.polygon([(x * k, y * k) for x, y in [(24, 10), (86, 10), (72, 32), (86, 54), (24, 54)]], fill=c)


DRAW = {
    "mic": _mic, "stop": _stop, "paste": _clipboard, "clear": _clear, "shield": _shield,
    "speaker": _speaker, "family": _family, "phone": _phone, "history": _clock,
    "settings": _gear, "globe": _globe, "scam": _octagon, "warn": _triangle,
    "safe": _okcircle, "check": _check, "dot": _dot, "thumbs": _thumbs, "report": _report,
}


def _rgba(hex_color):
    h = hex_color.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) + (255,)


@lru_cache(maxsize=512)
def pil_icon(name, size, color="#FFFFFF", inner=None):
    img, d, k = _canvas(size)
    fn = DRAW[name]
    if name in ("shield", "scam", "warn", "safe"):
        fn(d, k, _rgba(color), _rgba(inner) if inner else None)
    else:
        fn(d, k, _rgba(color))
    return img.resize((size, size), Image.LANCZOS)


def icon(name, size, color="#FFFFFF", inner=None):
    """Return a CTkImage for buttons and labels."""
    img = pil_icon(name, size * 2, color, inner)
    return ctk.CTkImage(light_image=img, dark_image=img, size=(size, size))
