"""
ScamShield - desktop app (v3)

Double-click "Start ScamShield.bat", or run:
    python scamshield_app.py

What the user does:
  1. Paste the message (or press "Speak" and read it out, in any of 10 languages)
  2. Press "Check this message"
  3. ScamShield shows SCAM / BE CAREFUL / LOOKS SAFE in big colours,
     explains why in the user's language, and reads the answer aloud
  4. One tap to ask a family member on WhatsApp, or to report to 1930
"""

import copy
import os
import csv
import random
import time
import json
import math
import sys
import threading
import tkinter as tk
import tkinter.font as tkfont
import webbrowser
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

import customtkinter as ctk
from PIL import Image, ImageDraw, ImageFilter, ImageOps, ImageTk

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from engine import analyse                                   # noqa: E402
from engine import classifier                                # noqa: E402
from ui.i18n import LANGUAGES, Translator, native_name       # noqa: E402
from ui.icons import icon, pil_icon                          # noqa: E402
from ui.theme import (ACCENT_CHOICES, BACKGROUNDS, DEFAULT_THEME, FONT_ORDER, FONTS,  # noqa: E402
                      LEGACY_THEMES, MOTIONS, SHAPES, SUITS, TEXT_SIZES, THEME_ORDER,
                      THEMES, VERDICT, font_family, get_theme, load_bundled_fonts, mix,
                      verdict_soft)
from voice import speech                                     # noqa: E402

USER_DIR = ROOT / "user_data"
USER_DIR.mkdir(exist_ok=True)
SETTINGS_FILE = USER_DIR / "settings.json"
HISTORY_FILE = USER_DIR / "history.json"
FEEDBACK_FILE = USER_DIR / "feedback.csv"
MAX_HISTORY = 200

DEFAULT_SETTINGS = {
    "language": "en",
    "user_name": "",
    "family": [{"name": "", "phone": ""} for _ in range(3)],
    "voice_gender": "female",
    "voice_speed": "slow",
    "auto_read": True,
    "accuracy": "fast",
    "theme": DEFAULT_THEME,
    "accent": "",
    "font": "clear",
    "shape": "fluid",
    "motion": "full",
    "background": "particles",
    "text_size": "l",
    "simple_mode": False,
    "alarm": True,
    "keep_history": True,
    "trusted_words": [],
    "setup_done": False,
}
OLD_LANG_NAMES = {name: code for code, name in LANGUAGES}
OLD_SIZES = {"Large": "l", "Extra large": "xl"}
VERDICT_ICON = {"SCAM": "scam", "SUSPICIOUS": "warn", "SAFE": "safe"}


# ================================================================== storage
def load_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return copy.deepcopy(default)


def save_json(path, data):
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"Could not save {path.name}: {e}")


def load_settings():
    data = load_json(SETTINGS_FILE, {})
    if not isinstance(data, dict):
        data = {}
    s = copy.deepcopy(DEFAULT_SETTINGS)
    s.update({k: v for k, v in data.items() if k in DEFAULT_SETTINGS})
    # --- migrate v2 settings
    if data.get("family_name") or data.get("family_phone"):
        if not any(isinstance(m, dict) and (m.get("name") or m.get("phone")) for m in s["family"]):
            s["family"] = [{"name": data.get("family_name", ""), "phone": data.get("family_phone", "")}]
    if s["language"] in OLD_LANG_NAMES:
        s["language"] = OLD_LANG_NAMES[s["language"]]
    if s["text_size"] in OLD_SIZES:
        s["text_size"] = OLD_SIZES[s["text_size"]]
    if "auto_speak" in data:
        s["auto_read"] = bool(data["auto_speak"])
    if data.get("first_run_done"):
        s["setup_done"] = True
    if s["theme"] not in THEMES:
        old = str(data.get("theme", "")).lower()
        s["theme"] = LEGACY_THEMES.get(old, "nano-arc" if old == "dark" else DEFAULT_THEME)
    if s["font"] not in FONTS:
        s["font"] = "clear"
    if s["shape"] not in SHAPES:
        s["shape"] = "fluid"
    if s["motion"] not in MOTIONS:
        s["motion"] = "full"
    if s["background"] not in BACKGROUNDS:
        s["background"] = "particles"
    if not (isinstance(s["accent"], str) and len(s["accent"]) == 7 and s["accent"].startswith("#")):
        s["accent"] = ""
    if s["text_size"] not in TEXT_SIZES:
        s["text_size"] = "l"
    fam = [m for m in s["family"] if isinstance(m, dict)][:3]
    while len(fam) < 3:
        fam.append({"name": "", "phone": ""})
    s["family"] = fam
    return s


def load_feedback():
    marks = {}
    if FEEDBACK_FILE.exists():
        try:
            with open(FEEDBACK_FILE, encoding="utf-8") as f:
                for row in csv.DictReader(f):
                    marks[row["text"].strip().lower()] = row["label"]
        except Exception:
            pass
    return marks


def round_rect(canvas, x1, y1, x2, y2, r, **kw):
    r = min(r, (x2 - x1) / 2, (y2 - y1) / 2)
    pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2,
           x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
    return canvas.create_polygon(pts, smooth=True, **kw)


_SHAPE_R = [22]


def rad(n):
    """Corner radius that follows the chosen shape (Round / Balanced / Sharp)."""
    return max(3, round(n * _SHAPE_R[0] / 22))


def rb(h):
    """Radius for a button of height h: a pill when Round, a softer box otherwise."""
    r = _SHAPE_R[0]
    return h // 2 if r >= 22 else (min(h // 2, 16) if r >= 14 else 6)


def effective_font(language, choice):
    """Style fonts only cover English letters, so Indian languages always use the clear font."""
    return choice if language == "en" else "clear"


def _rgb(hex_color):
    return tuple(int(hex_color[i:i + 2], 16) for i in (1, 3, 5))


# ================================================================== small widgets
class Choice(ctk.CTkFrame):
    """A row of big buttons where one is selected (clearer than a dropdown)."""

    def __init__(self, master, app, options, value, on_change=None, columns=None):
        super().__init__(master, fg_color="transparent")
        self.app, self.value, self.on_change = app, value, on_change
        self.buttons = {}
        columns = columns or len(options)
        for i, (val, label) in enumerate(options):
            b = ctk.CTkButton(self, text=label, font=app.f_btn_s, height=app.base + 30,
                              corner_radius=rad(14), border_width=2,
                              command=lambda v=val: self.set(v, notify=True))
            b.grid(row=i // columns, column=i % columns, sticky="ew", padx=4, pady=4)
            self.buttons[val] = b
        for c in range(columns):
            self.grid_columnconfigure(c, weight=1, uniform="c")
        self._paint()

    def set(self, value, notify=False):
        self.value = value
        self._paint()
        if notify and self.on_change:
            self.on_change(value)

    def _paint(self):
        th = self.app.th
        for val, b in self.buttons.items():
            if val == self.value:
                b.configure(fg_color=th["primary"], hover_color=th["primary_hover"],
                            text_color=th["on_primary"], border_color=th["primary"])
            else:
                b.configure(fg_color=th["surface2"], hover_color=mix(th["surface2"], th["primary"], 0.12),
                            text_color=th["ink"], border_color=th["border"])


class Tile(ctk.CTkFrame):
    """A clickable card (used for languages and themes)."""

    def __init__(self, master, app, command, selected=False, **kw):
        super().__init__(master, corner_radius=rad(16), border_width=3, **kw)
        self.app, self.command, self.selected = app, command, selected
        self.bind("<Button-1>", self._click)
        self.bind("<Enter>", lambda e: self._paint(hover=True))
        self.bind("<Leave>", lambda e: self._paint())
        self.configure(cursor="hand2")
        self._paint()

    def add(self, widget, **pack):
        widget.pack(**pack)
        widget.bind("<Button-1>", self._click)
        widget.bind("<Enter>", lambda e: self._paint(hover=True))
        try:
            widget.configure(cursor="hand2")
        except Exception:
            pass
        return widget

    def _click(self, _e=None):
        self.command()

    def set_selected(self, sel):
        self.selected = sel
        self._paint()

    def _paint(self, hover=False):
        th = self.app.th
        try:
            if self.selected:
                self.configure(fg_color=mix(th["surface"], th["primary"], 0.10), border_color=th["primary"])
            else:
                self.configure(fg_color=th["surface"],
                               border_color=mix(th["border"], th["primary"], 0.5) if hover else th["border"])
        except Exception:
            pass


def theme_preview(name, w=168, h=92):
    """A tiny picture of the app in a theme, for the theme picker."""
    th = THEMES[name]
    s = 3
    img = Image.new("RGB", (w * s, h * s), _rgb(th["bg"]))
    d = ImageDraw.Draw(img)
    c1, c2 = _rgb(th["header"][0]), _rgb(th["header"][1])
    for x in range(w * s):
        t = x / (w * s)
        d.line([(x, 0), (x, 30 * s)], fill=tuple(round(a + (b - a) * t) for a, b in zip(c1, c2)))
    d.ellipse([10 * s, 8 * s, 24 * s, 22 * s], fill=_rgb(th["header_ink"]))
    d.rounded_rectangle([30 * s, 12 * s, 80 * s, 18 * s], radius=3 * s, fill=_rgb(th["header_ink"]))
    d.rounded_rectangle([10 * s, 38 * s, (w - 10) * s, 62 * s], radius=6 * s,
                        fill=_rgb(th["surface"]), outline=_rgb(th["border"]), width=s)
    d.rounded_rectangle([18 * s, 46 * s, 60 * s, 55 * s], radius=4 * s, fill=_rgb(th["accent"]))
    d.rounded_rectangle([10 * s, 68 * s, (w - 10) * s, 84 * s], radius=6 * s, fill=_rgb(th["primary"]))
    img = img.resize((w, h), Image.LANCZOS)
    return ctk.CTkImage(light_image=img, dark_image=img, size=(w, h))


# ================================================================== header
class Header(tk.Canvas):
    """Nanotech banner: animated background, logo, greeting and big pill buttons."""

    def __init__(self, master, app):
        self.app = app
        th = app.th
        self.f_brand = tkfont.Font(family=app.fam, size=-(app.base + 4), weight="bold")
        self.f_greet = tkfont.Font(family=app.fam, size=-(app.base + 16), weight="bold")
        self.f_sub = tkfont.Font(family=app.fam, size=-(app.base + 1))
        self.f_pill = tkfont.Font(family=app.fam, size=-(app.base), weight="bold")
        self.pill_h = app.base + 26
        h = (22 + self.pill_h + 14 + self.f_greet.metrics("linespace")
             + 4 + self.f_sub.metrics("linespace") + 26)
        super().__init__(master, height=h, highlightthickness=0, bd=0, bg=th["header"][0])
        self.h = h
        self._imgs = []
        self._last_w = 0
        self._job = None
        self._parts = []
        self._dots = []
        self._mouse = None
        self._t = 0.0
        self._last = time.monotonic()
        self._bg_item = self._bg_extra = None
        self._arcs = []
        self._scan = []
        self.bind("<Configure>", self._on_resize)
        self.bind("<Motion>", lambda e=None: setattr(self, "_mouse", (e.x, e.y) if e is not None else None))
        self.bind("<Leave>", lambda e=None: setattr(self, "_mouse", None))

    def destroy(self):
        if self._job:
            try:
                self.after_cancel(self._job)
            except Exception:
                pass
            self._job = None
        super().destroy()

    def _on_resize(self, e):
        if abs(e.width - self._last_w) > 2:
            self._last_w = e.width
            self.redraw()

    # ---------------------------------------------------------- background art
    def _bake(self, w, h, mode):
        """Pre-draw the banner background (gradient + glow / aurora / grid)."""
        th = self.app.th
        c1, c2 = th["header"]
        ww = int(w * 1.7) if mode == "aurora" else w
        mask = Image.linear_gradient("L").rotate(90).resize((ww, h))
        img = Image.composite(Image.new("RGB", (ww, h), _rgb(c2)), Image.new("RGB", (ww, h), _rgb(c1)), mask)
        img = img.convert("RGBA")
        prim, sec, ter = _rgb(th["primary"]), _rgb(th["accent"]), _rgb(th["tertiary"])
        if mode == "aurora":
            layer = Image.new("RGBA", (ww, h), (0, 0, 0, 0))
            d = ImageDraw.Draw(layer)
            d.ellipse([ww * .04, -h * .7, ww * .36, h * 1.0], fill=prim + (170,))
            d.ellipse([ww * .34, h * .05, ww * .70, h * 1.8], fill=sec + (130,))
            d.ellipse([ww * .60, -h * .9, ww * .98, h * .8], fill=ter + (120,))
            layer = layer.filter(ImageFilter.GaussianBlur(h * .5))
            img = Image.alpha_composite(img, layer)
        else:
            gs = int(h * 3.2)
            fade = ImageOps.invert(Image.radial_gradient("L").resize((gs, gs))).point(lambda v: int(v * .42))
            glow = Image.new("RGBA", (gs, gs), prim + (0,))
            glow.putalpha(fade)
            layer = Image.new("RGBA", (ww, h), (0, 0, 0, 0))
            layer.paste(glow, (w - int(gs * .62), -int(gs * .42)), glow)
            img = Image.alpha_composite(img, layer)
        if mode == "grid":
            layer = Image.new("RGBA", (ww, h), (0, 0, 0, 0))
            d = ImageDraw.Draw(layer)
            ink = _rgb(th["header_ink"])
            for i, x in enumerate(range(0, ww, 30)):
                d.line([(x, 0), (x, h)], fill=ink + ((46 if i % 4 == 0 else 22),), width=1)
            for i, y in enumerate(range(0, h, 30)):
                d.line([(0, y), (ww, y)], fill=ink + ((46 if i % 4 == 0 else 22),), width=1)
            img = Image.alpha_composite(img, layer)
        return ImageTk.PhotoImage(img)

    def _on_off(self):
        return MOTIONS[self.app.s["motion"]] > 0

    def redraw(self):
        app, th = self.app, self.app.th
        w, h = max(self.winfo_width(), 400), self.h
        mode = app.s["background"]
        self.delete("all")
        self._imgs.clear()
        self._parts, self._dots, self._arcs, self._scan = [], [], [], []

        bg = self._bake(w, h, mode)
        self._imgs.append(bg)
        self._bg_item = self.create_image(0, 0, image=bg, anchor="nw")
        self._aurora_w = bg.width()

        c1 = th["header"][0]
        if mode == "particles":
            n = max(18, min(54, (w * h) // 7000))
            self._parts = [[random.uniform(0, w), random.uniform(0, h), random.uniform(-.35, .35),
                            random.uniform(-.35, .35), random.uniform(1.6, 3.2), random.random() < .68]
                           for _ in range(n)]
            for x, y, _vx, _vy, r, first in self._parts:
                col = mix(c1, th["primary"] if first else th["accent"], 1.0)
                self._dots.append(self.create_oval(x - r, y - r, x + r, y + r, fill=col, outline="", tags="dot"))

        # glowing edge line along the bottom that a bright spark runs across
        self.create_rectangle(0, h - 2, w, h, fill=mix(c1, th["primary"], .30), outline="")
        if mode != "none" or self._on_off():
            self._scan = [self.create_line(-300, h - 1, -120, h - 1, fill=mix(c1, th["primary"], .45), width=4),
                          self.create_line(-300, h - 1, -150, h - 1, fill=th["primary"], width=2)]

        # logo badge with a slowly turning nano ring
        y0 = 22
        badge = self.pill_h + 6
        light = th["mode"] == "light"
        bx, by = 24, y0 - 3
        self.create_oval(bx, by, bx + badge, by + badge,
                         fill="#FFFFFF" if light else th["header_ink"], outline="")
        logo = ImageTk.PhotoImage(pil_icon("shield", badge - 14, th["primary"] if light else th["header"][0],
                                           "#FFFFFF" if light else th["header_ink"]))
        self._imgs.append(logo)
        self.create_image(bx + 7, by + 7, image=logo, anchor="nw")
        ring = th["tertiary"] if not light else "#FFFFFF"
        self._arcs = [
            self.create_arc(bx - 6, by - 6, bx + badge + 6, by + badge + 6, start=0, extent=70, style="arc",
                            outline=ring, width=2),
            self.create_arc(bx - 6, by - 6, bx + badge + 6, by + badge + 6, start=180, extent=40, style="arc",
                            outline=mix(c1, ring, .6), width=2)]

        ink = th["header_ink"]
        cy = y0 + self.pill_h / 2
        self.create_text(24 + badge + 14, cy, text="ScamShield", font=self.f_brand, fill=ink, anchor="w")

        # pills (right side)
        pills = [("globe", native_name(app.s["language"]), app.open_language_picker)]
        if not app.s["simple_mode"]:
            pills.append(("history", app.t("btn_history"), app.open_history))
        pills.append(("settings", app.t("btn_settings"), app.open_settings))
        x = w - 24
        for name, label, cmd in reversed(pills):
            x = self._pill(x, y0, name, label, cmd) - 12

        # greeting
        gy = y0 + self.pill_h + 14
        self.create_text(28, gy, text=app.greeting(), font=self.f_greet, fill=ink, anchor="nw", width=w - 56)
        self.create_text(30, gy + self.f_greet.metrics("linespace") + 4, text=app.t("greet_sub"),
                         font=self.f_sub, fill=mix(ink, c1, 0.12), anchor="nw", width=w - 60)

        self._hw = w
        self._step(0)                       # draw the first frame
        if self._job is None and self._on_off():
            self._last = time.monotonic()
            self._job = self.after(33, self._tick)

    # ---------------------------------------------------------- animation
    def _tick(self):
        self._job = None
        try:
            if not self.winfo_exists():
                return
            sp = MOTIONS[self.app.s["motion"]]
            now = time.monotonic()
            dt = min(.1, now - self._last)
            self._last = now
            if sp > 0:
                if self.winfo_viewable():
                    self._t += dt * sp
                    self._step(dt * sp)
                self._job = self.after(33 if sp >= 1 else 50, self._tick)
        except tk.TclError:
            pass

    def _step(self, dt):
        th, h = self.app.th, self.h
        w = getattr(self, "_hw", self.winfo_width())
        t = self._t
        c1 = th["header"][0]
        mode = self.app.s["background"]
        k = dt * 60

        if mode == "aurora" and self._bg_item and self._aurora_w > w:
            off = (self._aurora_w - w) * (.5 + .5 * math.sin(t * .22))
            self.coords(self._bg_item, -off, 0)

        if mode == "particles" and self._parts:
            mx = self._mouse
            for i, p in enumerate(self._parts):
                if mx:
                    dx, dy = mx[0] - p[0], mx[1] - p[1]
                    d = math.hypot(dx, dy)
                    if 1 < d < 170:
                        p[2] += dx / d * .035 * k
                        p[3] += dy / d * .035 * k
                p[2] *= .985 ** k
                p[3] *= .985 ** k
                p[2] += random.uniform(-.02, .02) * k
                p[3] += random.uniform(-.02, .02) * k
                p[0] = (p[0] + p[2] * k) % w
                p[1] = (p[1] + p[3] * k) % h
                r = p[4]
                self.coords(self._dots[i], p[0] - r, p[1] - r, p[0] + r, p[1] + r)
            self.delete("lnk")
            pts, made = self._parts, 0
            for i in range(len(pts)):
                for j in range(i + 1, len(pts)):
                    d = math.hypot(pts[i][0] - pts[j][0], pts[i][1] - pts[j][1])
                    if d < 105 and made < 80:
                        col = mix(c1, th["primary"] if pts[i][5] else th["accent"], (1 - d / 105) * .85)
                        self.create_line(pts[i][0], pts[i][1], pts[j][0], pts[j][1], fill=col, tags="lnk")
                        made += 1
            if self._dots:
                self.tag_lower("lnk", "dot")

        if self._arcs:
            self.itemconfigure(self._arcs[0], start=(t * 95) % 360)
            self.itemconfigure(self._arcs[1], start=(180 - t * 60) % 360)
        if self._scan:
            x = ((t * 190) % (w + 520)) - 260
            self.coords(self._scan[0], x - 90, h - 1, x + 90, h - 1)
            self.coords(self._scan[1], x - 40, h - 1, x + 70, h - 1)

    def _pill(self, right, top, icon_name, label, cmd):
        th = self.app.th
        isz = self.app.base + 6
        tw = self.f_pill.measure(label)
        width = 18 + isz + 10 + tw + 22
        x1, x2, y2 = right - width, right, top + self.pill_h
        if th["mode"] == "light":
            base_fill, hover_fill = mix(th["header"][0], "#FFFFFF", 0.20), mix(th["header"][0], "#FFFFFF", 0.34)
        else:
            base_fill, hover_fill = mix(th["header"][0], th["header_ink"], 0.14), mix(th["header"][0], th["header_ink"], 0.26)
        outline = mix(th["header"][0], th["header_ink"], 0.55)
        tag = f"pill_{icon_name}"
        shape = round_rect(self, x1, top, x2, y2, rb(self.pill_h), fill=base_fill, outline=outline, width=2, tags=tag)
        ic = ImageTk.PhotoImage(pil_icon(icon_name, isz, th["header_ink"]))
        self._imgs.append(ic)
        self.create_image(x1 + 18, top + self.pill_h / 2, image=ic, anchor="w", tags=tag)
        self.create_text(x1 + 18 + isz + 10, top + self.pill_h / 2, text=label, font=self.f_pill,
                         fill=th["header_ink"], anchor="w", tags=tag)
        self.tag_bind(tag, "<Button-1>", lambda e=None: cmd())
        self.tag_bind(tag, "<Enter>", lambda e=None: (self.itemconfigure(shape, fill=hover_fill), self.configure(cursor="hand2")))
        self.tag_bind(tag, "<Leave>", lambda e=None: (self.itemconfigure(shape, fill=base_fill), self.configure(cursor="")))
        return x1


class Stage(tk.Canvas):
    """The page behind the content: soft nano glow, drifting particles, aurora or grid."""

    def __init__(self, master, app):
        super().__init__(master, highlightthickness=0, bd=0, bg=app.th["bg"])
        self.app = app
        self._imgs, self._parts, self._dots = [], [], []
        self._job = self._rd = None
        self._t = 0.0
        self._last = time.monotonic()
        self._lw = self._lh = 0
        self._mouse = None
        self._bg_item = None
        self._aw = 0
        self.bind("<Configure>", self._cfg)
        self.bind("<Motion>", lambda e=None: setattr(self, "_mouse", (e.x, e.y) if e is not None else None))
        self.bind("<Leave>", lambda e=None: setattr(self, "_mouse", None))

    def destroy(self):
        for j in (self._job, self._rd):
            if j:
                try:
                    self.after_cancel(j)
                except Exception:
                    pass
        self._job = self._rd = None
        super().destroy()

    def _cfg(self, e):
        self.app._layout()
        if abs(e.width - self._lw) > 3 or abs(e.height - self._lh) > 3:
            self._lw, self._lh = e.width, e.height
            if self._rd:
                self.after_cancel(self._rd)
            self._rd = self.after(90, self.redraw)

    def _bake(self, w, h, mode):
        th = self.app.th
        sw, sh = max(40, w // 3), max(40, h // 3)
        ww = int(sw * 1.5) if mode == "aurora" else sw
        img = Image.new("RGBA", (ww, sh), _rgb(th["bg"]) + (255,))
        layer = Image.new("RGBA", (ww, sh), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        prim, sec, ter = _rgb(th["primary"]), _rgb(th["accent"]), _rgb(th["tertiary"])
        a = 70 if th["mode"] == "dark" else 46
        if mode == "aurora":
            d.ellipse([ww * .02, -sh * .3, ww * .40, sh * .55], fill=prim + (a + 30,))
            d.ellipse([ww * .36, sh * .35, ww * .78, sh * 1.2], fill=sec + (a + 10,))
            d.ellipse([ww * .62, -sh * .4, ww * 1.0, sh * .5], fill=ter + (a,))
        else:
            d.ellipse([ww * .62, -sh * .35, ww * 1.2, sh * .45], fill=prim + (a,))
            d.ellipse([-ww * .25, sh * .62, ww * .38, sh * 1.35], fill=sec + (a - 18,))
        layer = layer.filter(ImageFilter.GaussianBlur(sh * .14))
        img = Image.alpha_composite(img, layer).convert("RGB")
        return ImageTk.PhotoImage(img.resize((int(ww * 3), int(sh * 3)), Image.BICUBIC))

    def redraw(self):
        self._rd = None
        app, th = self.app, self.app.th
        w, h = self.winfo_width(), self.winfo_height()
        if w < 50 or h < 50:
            return
        mode = app.s["background"]
        self.delete("all")
        self._imgs, self._parts, self._dots = [], [], []
        bg = self._bake(w, h, mode)
        self._imgs.append(bg)
        self._bg_item = self.create_image(0, 0, image=bg, anchor="nw")
        self._aw = bg.width()
        if mode == "grid":
            col = mix(th["bg"], th["primary"], .13)
            for i, x in enumerate(range(0, w, 36)):
                self.create_line(x, 0, x, h, fill=mix(th["bg"], th["primary"], .20) if i % 4 == 0 else col)
            for i, y in enumerate(range(0, h, 36)):
                self.create_line(0, y, w, y, fill=mix(th["bg"], th["primary"], .20) if i % 4 == 0 else col)
        if mode == "particles":
            n = max(16, min(46, (w * h) // 17000))
            self._parts = [[random.uniform(0, w), random.uniform(0, h), random.uniform(-.3, .3),
                            random.uniform(-.3, .3), random.uniform(1.6, 3.0), random.random() < .7]
                           for _ in range(n)]
            for x, y, _a, _b, r, first in self._parts:
                col = mix(th["bg"], th["primary"] if first else th["accent"], .65)
                self._dots.append(self.create_oval(x - r, y - r, x + r, y + r, fill=col, outline="", tags="dot"))
        self._step(0)
        if self._job is None and MOTIONS[app.s["motion"]] > 0:
            self._last = time.monotonic()
            self._job = self.after(40, self._tick)

    def _tick(self):
        self._job = None
        try:
            if not self.winfo_exists():
                return
            sp = MOTIONS[self.app.s["motion"]]
            now = time.monotonic()
            dt = min(.1, now - self._last)
            self._last = now
            if sp > 0:
                if self.winfo_viewable():
                    self._t += dt * sp
                    self._step(dt * sp)
                self._job = self.after(40 if sp >= 1 else 60, self._tick)
        except tk.TclError:
            pass

    def _step(self, dt):
        th = self.app.th
        w, h = self.winfo_width(), self.winfo_height()
        mode = self.app.s["background"]
        k = dt * 60
        if mode == "aurora" and self._bg_item and self._aw > w:
            self.coords(self._bg_item, -(self._aw - w) * (.5 + .5 * math.sin(self._t * .15)), 0)
        if mode == "particles" and self._parts:
            mx = self._mouse
            for i, p in enumerate(self._parts):
                if mx:
                    dx, dy = mx[0] - p[0], mx[1] - p[1]
                    d = math.hypot(dx, dy)
                    if 1 < d < 190:
                        p[2] += dx / d * .03 * k
                        p[3] += dy / d * .03 * k
                p[2] = p[2] * .985 ** k + random.uniform(-.02, .02) * k
                p[3] = p[3] * .985 ** k + random.uniform(-.02, .02) * k
                p[0] = (p[0] + p[2] * k) % w
                p[1] = (p[1] + p[3] * k) % h
                r = p[4]
                self.coords(self._dots[i], p[0] - r, p[1] - r, p[0] + r, p[1] + r)
            self.delete("lnk")
            pts, made = self._parts, 0
            for i in range(len(pts)):
                for j in range(i + 1, len(pts)):
                    d = math.hypot(pts[i][0] - pts[j][0], pts[i][1] - pts[j][1])
                    if d < 120 and made < 60:
                        self.create_line(pts[i][0], pts[i][1], pts[j][0], pts[j][1], tags="lnk",
                                         fill=mix(th["bg"], th["primary"] if pts[i][5] else th["accent"], (1 - d / 120) * .55))
                        made += 1
            if self._dots:
                self.tag_lower("lnk", "dot")


# ================================================================== risk meter
class RiskMeter(tk.Canvas):
    COLORS = ["#2E7D32", "#4E9A2E", "#7BAE26", "#AFC01E", "#E5BC12",
              "#F5A000", "#F07F0C", "#E85D14", "#DD3E1E", "#D32F2F"]

    def __init__(self, master, score, bg, empty, height=26):
        super().__init__(master, height=height, bg=bg, highlightthickness=0, bd=0)
        self.score, self.empty, self.hh = score, empty, height
        self.bind("<Configure>", lambda e: self.redraw())

    def redraw(self):
        self.delete("all")
        w = self.winfo_width()
        n, gap = 10, 6
        seg = (w - gap * (n - 1)) / n
        filled = max(1, math.ceil(self.score / 10))
        for i in range(n):
            x = i * (seg + gap)
            round_rect(self, x, 2, x + seg, self.hh - 2, 8,
                       fill=self.COLORS[i] if i < filled else self.empty, outline="")


# ================================================================== app
class ScamShieldApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        load_bundled_fonts()
        self.s = load_settings()
        self.tr = Translator(self.s["language"])
        self.tr_en = Translator("en")
        self.history = load_json(HISTORY_FILE, [])
        self.feedback = load_feedback()
        self.speaker = speech.Speaker()
        self.recorder = None
        self.listening = False
        self.voice_pair = None          # (native text, english translation) from the mic
        self.last_text = ""
        self.last_result = None
        self._wraps = []
        self._wrap_job = None
        self.drawer = None
        self._cw = 900

        self.title("ScamShield")
        self.geometry("1060x900")
        self.minsize(880, 660)
        ico = ROOT / "assets" / "scamshield.ico"
        if sys.platform == "win32" and ico.exists():
            try:
                self.iconbitmap(str(ico))
            except Exception:
                pass

        self._apply_look()
        self._build()
        self.bind("<Configure>", self._on_resize)
        self.bind("<Control-Return>", lambda e: self.check())
        self.after(400, self._ensure_model)
        if not self.s["setup_done"]:
            self.after(300, lambda: WelcomeWizard(self))

    # -------------------------------------------------------------- look & text
    def t(self, key, **kw):
        return self.tr.t(key, **kw)

    def _apply_look(self):
        self.th = get_theme(self.s["theme"], self.s.get("accent") or None)
        _SHAPE_R[0] = SHAPES[self.s["shape"]]
        ctk.set_appearance_mode(self.th["mode"])
        self.configure(fg_color=self.th["bg"])
        self.fam = font_family(effective_font(self.s["language"], self.s["font"]))
        b = self.base = TEXT_SIZES[self.s["text_size"]]

        def F(size, weight="normal"):
            return ctk.CTkFont(family=self.fam, size=size, weight=weight)
        self.f_verdict = F(b + 22, "bold")
        self.f_title = F(b + 8, "bold")
        self.f_head = F(b + 4, "bold")
        self.f_body = F(b)
        self.f_bold = F(b, "bold")
        self.f_small = F(b - 2)
        self.f_btn = F(b + 2, "bold")
        self.f_btn_s = F(b, "bold")
        self.f_check = F(b + 6, "bold")
        self.f_text = F(b + 2)

    def greeting(self):
        h = datetime.now().hour
        g = self.t("greet_morning" if h < 12 else "greet_afternoon" if h < 17 else "greet_evening")
        name = self.s["user_name"].strip()
        return f"{g}, {name}" if name else g

    def family_members(self):
        return [m for m in self.s["family"] if m.get("name", "").strip() or m.get("phone", "").strip()]

    def first_family_name(self):
        return next((m["name"].strip() for m in self.s["family"] if m.get("name", "").strip()), "")

    def wrap(self, label, margin):
        self._wraps.append((label, margin))
        label.configure(wraplength=max(240, self._cw - margin))
        return label

    def _on_resize(self, e):
        if e.widget is not self:
            return
        if self._wrap_job:
            self.after_cancel(self._wrap_job)
        self._wrap_job = self.after(120, self._rewrap)

    def _rewrap(self):
        self._layout()
        w = self._cw
        alive = []
        for label, margin in self._wraps:
            try:
                label.configure(wraplength=max(240, w - margin))
                alive.append((label, margin))
            except Exception:
                pass
        self._wraps = alive

    # -------------------------------------------------------------- layout
    def _build(self):
        th = self.th
        self._wraps = []
        self.header = Header(self, self)
        self.header.pack(fill="x")

        # footer helpline strip
        foot = ctk.CTkFrame(self, fg_color=mix(th["bg"], th["primary"], 0.12), corner_radius=0)
        foot.pack(side="bottom", fill="x")
        inner = ctk.CTkFrame(foot, fg_color="transparent")
        inner.pack(fill="x", padx=26, pady=10)
        red = VERDICT["SCAM"]["banner"] if th["mode"] == "light" else "#FF8A80"
        ctk.CTkLabel(inner, text="", image=icon("phone", self.base + 8, red)).pack(side="left", padx=(0, 10))
        self.wrap(ctk.CTkLabel(inner, text=self.t("footer"), font=self.f_small, text_color=th["ink"],
                               justify="left", anchor="w"), 120).pack(side="left", fill="x")

        # full-width animated stage; the content panel floats in the middle of it
        self.stage = Stage(self, self)
        self.stage.pack(fill="both", expand=True)
        self.body = ctk.CTkScrollableFrame(self.stage, fg_color=mix(th["bg"], th["surface"], .55),
                                           bg_color=th["bg"], corner_radius=rad(24),
                                           border_width=2, border_color=th["border"],
                                           scrollbar_button_color=th["border"],
                                           scrollbar_button_hover_color=mix(th["border"], th["ink"], 0.2))
        tk.Place.place_configure(self.body._parent_frame, x=0, y=14, anchor="n", width=700, height=400)
        self._layout()

        self._build_input_card()
        self._build_check_button()
        self.result_holder = ctk.CTkFrame(self.body, fg_color="transparent")
        self.result_holder.pack(fill="x", padx=26, pady=(0, 24))
        self.after(60, self._rewrap)

    def _layout(self):
        """Centre the content panel (leaving room for the settings drawer when it is open)."""
        try:
            w, h = self.stage.winfo_width(), self.stage.winfo_height()
            if w < 50 or h < 50:
                return
            dr = self.drawer
            avail = w - (dr.dw if dr is not None else 0)
            bw = max(360, min(900, avail - 36))
            self._cw = bw
            tk.Place.place_configure(self.body._parent_frame, x=avail / 2, y=14, anchor="n", width=bw, height=max(100, h - 28))
            if dr is not None:
                dr.reposition()
        except (tk.TclError, AttributeError):
            pass

    def _card(self, parent=None):
        th = self.th
        return ctk.CTkFrame(parent or self.body, fg_color=th["surface"], corner_radius=rad(22),
                            border_width=2, border_color=th["border"])

    def _badge(self, parent, text, color, ink):
        size = self.base + 24
        return ctk.CTkLabel(parent, text=text, width=size, height=size, corner_radius=size // 2,
                            fg_color=color, text_color=ink, font=self.f_head)

    def _build_input_card(self):
        th = self.th
        card = self._card()
        card.pack(fill="x", padx=26, pady=(22, 14))

        top = ctk.CTkFrame(card, fg_color="transparent")
        top.pack(fill="x", padx=24, pady=(20, 6))
        self._badge(top, "1", th["primary"], th["on_primary"]).pack(side="left", anchor="n", padx=(0, 14))
        titles = ctk.CTkFrame(top, fg_color="transparent")
        titles.pack(side="left", fill="x", expand=True)
        ctk.CTkLabel(titles, text=self.t("step1_title"), font=self.f_title, text_color=th["ink"],
                     anchor="w").pack(anchor="w")
        self.wrap(ctk.CTkLabel(titles, text=self.t("step1_hint"), font=self.f_small, text_color=th["muted"],
                               justify="left", anchor="w"), 220).pack(anchor="w")

        self.textbox = ctk.CTkTextbox(card, height=150 + self.base * 2, font=self.f_text, wrap="word",
                                      fg_color=th["input"], text_color=th["ink"], border_width=2,
                                      border_color=th["border"], corner_radius=rad(16),
                                      scrollbar_button_color=th["border"])
        self.textbox.pack(fill="x", padx=24, pady=(10, 12))

        row = ctk.CTkFrame(card, fg_color="transparent")
        row.pack(fill="x", padx=24, pady=(0, 6))
        row.grid_columnconfigure((0, 1, 2), weight=1, uniform="r")
        h = self.base + 40
        self.speak_btn = ctk.CTkButton(row, text=self.t("btn_speak"), image=icon("mic", self.base + 10, th["on_accent"]),
                                       compound="left", font=self.f_btn, height=h, corner_radius=rb(h),
                                       fg_color=th["accent"], hover_color=th["accent_hover"],
                                       text_color=th["on_accent"], command=self.toggle_listen)
        self.speak_btn.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        soft = dict(font=self.f_btn, height=h, corner_radius=rb(h), fg_color=th["surface2"],
                    hover_color=mix(th["surface2"], th["primary"], 0.12), text_color=th["ink"],
                    border_width=2, border_color=th["border"], compound="left")
        ctk.CTkButton(row, text=self.t("btn_paste"), image=icon("paste", self.base + 6, th["ink"]),
                      command=self.paste, **soft).grid(row=0, column=1, sticky="ew", padx=8)
        ctk.CTkButton(row, text=self.t("btn_clear"), image=icon("clear", self.base + 4, th["ink"]),
                      command=self.clear, **soft).grid(row=0, column=2, sticky="ew", padx=(8, 0))

        self.status = ctk.CTkLabel(card, text="", font=self.f_small, text_color=th["muted"],
                                   justify="left", anchor="w")
        self.wrap(self.status, 160)
        self.status.pack(fill="x", padx=26, pady=(4, 16))

    def _build_check_button(self):
        th = self.th
        h = self.base + 56
        self.check_btn = ctk.CTkButton(
            self.body, text=self.t("btn_check"),
            image=icon("shield", self.base + 18, th["on_primary"], th["primary"]),
            compound="left", font=self.f_check, height=h, corner_radius=rad(22),
            fg_color=th["primary"], hover_color=th["primary_hover"], text_color=th["on_primary"],
            border_width=0, command=self.check)
        self.check_btn.pack(fill="x", padx=26, pady=(4, 20))

    def set_status(self, text, color=None):
        try:
            self.status.configure(text=text, text_color=color or self.th["muted"])
        except Exception:
            pass

    # -------------------------------------------------------------- voice
    def speak(self, text, fallback_en=None, lang=None):
        self.speaker.say(text, lang=lang or self.s["language"], gender=self.s["voice_gender"],
                         speed=self.s["voice_speed"], fallback_en=fallback_en,
                         on_offline=lambda: self.after(0, lambda: self.set_status(self.t("voice_offline"))))

    def toggle_listen(self):
        if self.listening:
            self._stop_listen()
        else:
            self._start_listen()

    def _start_listen(self):
        self.speaker.stop()
        try:
            self.recorder = speech.Recorder()
            self.recorder.start()
        except Exception as e:
            print(f"(Microphone error: {e})")
            self.set_status(self.t("mic_error"), VERDICT["SCAM"]["banner"])
            return
        self.listening = True
        red = VERDICT["SCAM"]["banner"]
        self.speak_btn.configure(text=self.t("btn_stop"), image=icon("stop", self.base + 8, "#FFFFFF"),
                                 fg_color=red, hover_color=mix(red, "#000000", 0.15), text_color="#FFFFFF")
        self.set_status(self.t("listening"), self.th["ink"])
        self._pulse()

    def _pulse(self):
        if not self.listening:
            return
        lvl = self.recorder.level if self.recorder else 0
        self.speak_btn.configure(fg_color=mix(VERDICT["SCAM"]["banner"], "#FF8A80", min(1.0, lvl)))
        self.after(90, self._pulse)

    def _stop_listen(self):
        self.listening = False
        th = self.th
        self.speak_btn.configure(text=self.t("btn_speak"), image=icon("mic", self.base + 10, th["on_accent"]),
                                 fg_color=th["accent"], hover_color=th["accent_hover"], text_color=th["on_accent"],
                                 state="disabled")
        audio = self.recorder.stop() if self.recorder else None
        size = speech.MODEL_SIZES.get(self.s["accuracy"], "small")
        self.set_status(self.t("understanding") if size in speech._whisper else self.t("getting_ready"), th["ink"])
        lang, acc = self.s["language"], self.s["accuracy"]

        def work():
            try:
                native, english = speech.transcribe(audio, language=lang, accuracy=acc)
                err = None
            except Exception as e:
                native, english, err = "", "", e
            self.after(0, lambda: self._got_speech(native, english, err))
        threading.Thread(target=work, daemon=True).start()

    def _got_speech(self, native, english, err):
        self.speak_btn.configure(state="normal")
        if err:
            print(f"(Speech error: {err})")
            self.set_status(self.t("mic_error"), VERDICT["SCAM"]["banner"])
            return
        if not native:
            self.set_status(self.t("no_speech"))
            self.speak(self.t("no_speech"), fallback_en=self.tr_en.t("no_speech"))
            return
        self.textbox.delete("1.0", "end")
        self.textbox.insert("1.0", native)
        self.voice_pair = (native, english)
        self.set_status("")
        self.check()

    # -------------------------------------------------------------- input buttons
    def paste(self):
        try:
            text = self.clipboard_get()
        except Exception:
            text = ""
        if not text.strip():
            self.set_status(self.t("paste_empty"))
            return
        self.textbox.delete("1.0", "end")
        self.textbox.insert("1.0", text.strip())
        self.voice_pair = None
        self.set_status("")

    def clear(self):
        self.textbox.delete("1.0", "end")
        self.voice_pair = None
        self.last_text, self.last_result = "", None
        for w in self.result_holder.winfo_children():
            w.destroy()
        self.speaker.stop()
        self.set_status("")
        self.textbox.focus_set()

    # -------------------------------------------------------------- checking
    def engine_settings(self):
        fam = self.family_members()
        return {"user_name": self.s["user_name"],
                "family_name": fam[0]["name"] if fam else "",
                "family_phone": fam[0]["phone"] if fam else "",
                "trusted_words": self.s["trusted_words"]}

    def check(self, from_history=False):
        text = self.textbox.get("1.0", "end").strip()
        if len(text) < 4:
            self.set_status(self.t("empty"))
            self.speak(self.t("empty"), fallback_en=self.tr_en.t("empty"))
            return
        to_check, english = text, None
        vp = self.voice_pair
        if vp and vp[0].strip() == text and vp[1] and vp[1] != text:
            english = vp[1]
            to_check = f"{text}\n{english}"       # native words + English translation
        r = analyse(to_check, self.engine_settings())
        if r["verdict"] == "EMPTY":
            self.set_status(self.t("empty"))
            return
        r = self._apply_personal_marks(text, r)
        self.last_text, self.last_result = text, r
        self.show_result(r)
        if not from_history:
            self._add_history(text, english, r)
        self.set_status("")
        alarm = r["verdict"] == "SCAM" and self.s["alarm"]
        if alarm:
            speech.play_alarm()
        if self.s["auto_read"]:
            self.after(800 if alarm else 50, self.read_result)

    def _apply_personal_marks(self, text, r):
        """Respect the user's earlier correction for this exact message,
        but never call a message with a strong red flag 'safe'."""
        mark = self.feedback.get(text.strip().lower())
        r["personal"] = None
        if mark == "scam" and r["verdict"] != "SCAM":
            r["verdict"], r["personal"] = "SCAM", "scam"
            r["score"] = max(r["score"], 60)
        elif mark == "safe" and r["verdict"] == "SUSPICIOUS":
            r["verdict"], r["personal"] = "SAFE", "safe"
        return r

    # ---- explanation in the user's language
    def reasons_for(self, r, tr):
        out = []
        if r.get("personal"):
            out.append(tr.t(f"user_marked_{r['personal']}"))
        for name in r.get("matched_rules", [])[:3]:
            out.append(tr.t(f"rule_{name}"))
        for reason in r.get("reasons", []):
            code = getattr(reason, "code", None)
            if code and len(out) < 5:
                out.append(tr.t(code, **getattr(reason, "params", {})))
        if r["verdict"] == "SCAM" and not out:
            out.append(tr.t("generic_scam"))
        return out

    def steps_for(self, r, tr):
        fam = self.first_family_name()
        v = r["verdict"]
        if v == "SCAM":
            steps = [tr.t("step_scam_1")] if r.get("urls") else []
            steps += [tr.t("step_scam_2"), tr.t("step_scam_3"),
                      tr.t("step_ask_family", family=fam) if fam else tr.t("step_ask_generic"),
                      tr.t("step_scam_4")]
        elif v == "SUSPICIOUS":
            steps = [tr.t("step_sus_1"),
                     tr.t("step_sus_2", family=fam) if fam else tr.t("step_sus_2_generic"),
                     tr.t("step_sus_3")]
        else:
            steps = [tr.t("step_safe_1"), tr.t("step_safe_2")]
        return steps

    def speech_for(self, r, tr):
        v = r["verdict"]
        say = tr.t({"SCAM": "say_scam", "SUSPICIOUS": "say_sus", "SAFE": "say_safe"}[v])
        name = self.s["user_name"].strip()
        parts = [f"{name}, {say}" if name else say[:1].upper() + say[1:]]
        if v != "SAFE":
            parts += self.reasons_for(r, tr)[:2]
        steps = self.steps_for(r, tr)
        parts += steps[-3:] if v == "SCAM" else steps[1:]
        return " ".join(p if p.rstrip()[-1:] in ".!?।" else p + "." for p in parts if p)

    def read_result(self):
        if self.last_result:
            self.speak(self.speech_for(self.last_result, self.tr),
                       fallback_en=self.speech_for(self.last_result, self.tr_en))

    # -------------------------------------------------------------- result card
    def show_result(self, r):
        for w in self.result_holder.winfo_children():
            w.destroy()
        th = self.th
        v = r["verdict"]
        vc = VERDICT[v]
        soft = verdict_soft(v, th)
        ink = th["ink"]

        card = ctk.CTkFrame(self.result_holder, fg_color=soft, corner_radius=rad(24),
                            border_width=3, border_color=vc["banner"])
        card.pack(fill="x")

        # --- verdict banner
        banner = ctk.CTkFrame(card, fg_color=vc["banner"], corner_radius=rad(20))
        banner.pack(fill="x", padx=10, pady=(10, 0))
        brow = ctk.CTkFrame(banner, fg_color="transparent")
        brow.pack(fill="x", padx=22, pady=18)
        big = self.base * 3 + 18
        ctk.CTkLabel(brow, text="", image=icon(VERDICT_ICON[v], big, vc["ink"], vc["banner"])
                     ).pack(side="left", padx=(0, 20))
        tbox = ctk.CTkFrame(brow, fg_color="transparent")
        tbox.pack(side="left", fill="x", expand=True)
        ctk.CTkLabel(tbox, text=self.t(f"verdict_{v}"), font=self.f_verdict, text_color=vc["ink"],
                     anchor="w").pack(anchor="w")
        self.wrap(ctk.CTkLabel(tbox, text=self.t(f"verdict_{v}_sub"), font=self.f_head, text_color=vc["ink"],
                               anchor="w", justify="left"), big + 200).pack(anchor="w")

        # --- risk meter
        mrow = ctk.CTkFrame(card, fg_color="transparent")
        mrow.pack(fill="x", padx=30, pady=(16, 0))
        ctk.CTkLabel(mrow, text=f"{self.t('risk')}: {r['score']}/100", font=self.f_bold,
                     text_color=ink).pack(side="left", padx=(0, 16))
        RiskMeter(mrow, r["score"], soft, mix(soft, ink, 0.12), height=self.base + 8
                  ).pack(side="left", fill="x", expand=True)

        # --- why
        reasons = self.reasons_for(r, self.tr)
        if reasons:
            self._section_title(card, self.t("why_title"), "warn" if v != "SAFE" else "safe", vc["banner"])
            for reason in reasons:
                row = ctk.CTkFrame(card, fg_color="transparent")
                row.pack(fill="x", padx=38, pady=3)
                ctk.CTkLabel(row, text="", image=icon("dot", 14, vc["banner"])).pack(
                    side="left", anchor="n", pady=self.base // 2, padx=(0, 12))
                self.wrap(ctk.CTkLabel(row, text=reason, font=self.f_body, text_color=ink, justify="left",
                                       anchor="w"), 200).pack(side="left", fill="x")

        # --- what to do
        self._section_title(card, self.t("todo_title"), "check", vc["banner"])
        for i, step in enumerate(self.steps_for(r, self.tr), 1):
            row = ctk.CTkFrame(card, fg_color="transparent")
            row.pack(fill="x", padx=36, pady=4)
            size = self.base + 14
            ctk.CTkLabel(row, text=str(i), width=size, height=size, corner_radius=size // 2,
                         fg_color=vc["banner"], text_color=vc["ink"], font=self.f_bold
                         ).pack(side="left", anchor="n", padx=(0, 12))
            self.wrap(ctk.CTkLabel(row, text=step, font=self.f_body, text_color=ink, justify="left",
                                   anchor="w"), 210).pack(side="left", fill="x")

        # --- actions
        actions = ctk.CTkFrame(card, fg_color="transparent")
        actions.pack(fill="x", padx=24, pady=(20, 8))
        actions.grid_columnconfigure((0, 1, 2), weight=1, uniform="a")
        h = self.base + 40
        btn = dict(font=self.f_btn_s, height=h, corner_radius=rad(16), compound="left",
                   fg_color=th["surface"], hover_color=mix(th["surface"], th["primary"], 0.10),
                   text_color=ink, border_width=2, border_color=th["border"])
        isz = self.base + 6
        fam = self.first_family_name()
        ctk.CTkButton(actions, text=self.t("btn_read"), image=icon("speaker", isz, th["primary"]),
                      command=self.read_result, **btn).grid(row=0, column=0, sticky="ew", padx=(0, 6))
        ctk.CTkButton(actions, text=self.t("btn_family") + (f" ({fam})" if fam else ""),
                      image=icon("family", isz, "#1FA855"), command=self.ask_family, **btn
                      ).grid(row=0, column=1, sticky="ew", padx=6)
        rep = dict(btn)
        red = VERDICT["SCAM"]["banner"]
        if v == "SCAM":
            rep.update(fg_color=red, hover_color=mix(red, "#000000", 0.15), text_color="#FFFFFF", border_color=red)
        ctk.CTkButton(actions, text=self.t("btn_report"),
                      image=icon("report", isz, "#FFFFFF" if v == "SCAM" else red),
                      command=self.report, **rep).grid(row=0, column=2, sticky="ew", padx=(6, 0))

        # --- feedback (personal learning)
        if not self.s["simple_mode"]:
            fb = ctk.CTkFrame(card, fg_color="transparent")
            fb.pack(fill="x", padx=28, pady=(8, 20))
            ctk.CTkLabel(fb, text=self.t("wrong_q"), font=self.f_small, text_color=th["muted"]).pack(side="left")
            small = dict(font=self.f_small, height=self.base + 22, corner_radius=rad(12), fg_color="transparent",
                         hover_color=mix(soft, ink, 0.08), text_color=ink, border_width=2,
                         border_color=mix(soft, ink, 0.25))
            ctk.CTkButton(fb, text=self.t("btn_was_scam"), command=lambda: self.mark("scam"), **small
                          ).pack(side="left", padx=(12, 6))
            ctk.CTkButton(fb, text=self.t("btn_was_safe"), command=lambda: self.mark("safe"), **small
                          ).pack(side="left", padx=6)
        else:
            ctk.CTkFrame(card, fg_color="transparent", height=14).pack()

        self.after(60, self._rewrap)
        self.after(150, self._scroll_to_result)

    def _section_title(self, card, text, icon_name, color):
        row = ctk.CTkFrame(card, fg_color="transparent")
        row.pack(fill="x", padx=30, pady=(18, 6))
        ctk.CTkLabel(row, text="", image=icon(icon_name, self.base + 6, color, "#FFFFFF")).pack(side="left", padx=(0, 10))
        ctk.CTkLabel(row, text=text, font=self.f_head, text_color=self.th["ink"]).pack(side="left")

    def _scroll_to_result(self):
        try:
            self.body.update_idletasks()
            total = max(1, self.body.winfo_height())
            self.body._parent_canvas.yview_moveto(max(0.0, (self.result_holder.winfo_y() - 30) / total))
        except Exception:
            pass

    # -------------------------------------------------------------- family & report
    def ask_family(self):
        members = [m for m in self.family_members() if any(ch.isdigit() for ch in m.get("phone", ""))]
        if not members:
            self.set_status(self.t("no_family"))
            self.open_settings("me")
            return
        if len(members) == 1:
            self._whatsapp(members[0])
            return
        win = self._dialog(self.t("pick_family"), 560, 170 + (self.base + 50) * len(members))
        ctk.CTkLabel(win, text=self.t("pick_family"), font=self.f_head, text_color=self.th["ink"]).pack(pady=(26, 14))
        for m in members:
            ctk.CTkButton(win, text=m["name"] or m["phone"], image=icon("family", self.base + 6, "#FFFFFF"),
                          compound="left", font=self.f_btn, height=self.base + 40, corner_radius=rad(16),
                          fg_color="#1FA855", hover_color="#178A45", text_color="#FFFFFF",
                          command=lambda m=m: (win.destroy(), self._whatsapp(m))).pack(fill="x", padx=40, pady=6)

    def _whatsapp(self, member):
        phone = "".join(ch for ch in member["phone"] if ch.isdigit())
        if len(phone) == 10:
            phone = "91" + phone
        verdict = self.t(f"verdict_{self.last_result['verdict']}") if self.last_result else ""
        msg = self.t("family_msg", family=member.get("name") or "", verdict=verdict)
        msg += f'\n\n"{self.last_text}"'
        webbrowser.open(f"https://wa.me/{phone}?text={quote(msg)}")

    def _dialog(self, title, w, h):
        win = ctk.CTkToplevel(self)
        win.title(title)
        win.geometry(f"{w}x{h}")
        win.configure(fg_color=self.th["bg"])
        win.transient(self)
        win.after(150, lambda: self._safe_grab(win))
        return win

    @staticmethod
    def _safe_grab(win):
        try:
            win.grab_set()
            win.focus_force()
        except Exception:
            pass

    def report(self):
        th = self.th
        red = VERDICT["SCAM"]["banner"]
        win = self._dialog(self.t("btn_report"), 660, 540 + self.base * 5)
        ctk.CTkLabel(win, text="", image=icon("phone", 64, red if th["mode"] == "light" else "#FF8A80")).pack(pady=(28, 6))
        ctk.CTkLabel(win, text=self.t("report_title"), font=self.f_head, text_color=th["ink"],
                     wraplength=580).pack(pady=(4, 6))
        ctk.CTkLabel(win, text=self.t("report_call"), font=self.f_body, text_color=th["muted"],
                     wraplength=580).pack()
        ctk.CTkLabel(win, text="1930", font=ctk.CTkFont(family=self.fam, size=84, weight="bold"),
                     text_color=red if th["mode"] == "light" else "#FF8A80").pack(pady=4)
        ctk.CTkLabel(win, text=self.t("report_bank"), font=self.f_body, text_color=th["ink"],
                     wraplength=580).pack(pady=(0, 16))
        ctk.CTkButton(win, text=self.t("open_site"), font=self.f_btn, height=self.base + 40, corner_radius=rad(16),
                      fg_color=th["primary"], hover_color=th["primary_hover"], text_color=th["on_primary"],
                      command=lambda: webbrowser.open("https://cybercrime.gov.in")).pack(fill="x", padx=60, pady=4)
        ctk.CTkButton(win, text=self.t("btn_close"), font=self.f_body, height=self.base + 30, corner_radius=rad(16),
                      fg_color=th["surface2"], hover_color=mix(th["surface2"], th["ink"], 0.08), text_color=th["ink"],
                      command=win.destroy).pack(fill="x", padx=60, pady=8)
        self.speak(self.t("report_msg"), fallback_en=self.tr_en.t("report_msg"))

    # -------------------------------------------------------------- personal learning
    def mark(self, label):
        if not self.last_text:
            return
        rows = [self.last_text]
        vp = self.voice_pair
        if vp and vp[0].strip() == self.last_text and vp[1] and vp[1] != self.last_text:
            rows.append(vp[1])
        new = not FEEDBACK_FILE.exists()
        with open(FEEDBACK_FILE, "a", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            if new:
                w.writerow(["label", "text"])
            for text in rows:
                w.writerow([label, text])
        self.feedback[self.last_text.strip().lower()] = label
        self.set_status(self.t("thanks_learn"), self.th["ink"])
        self._retrain(done_msg=self.t("thanks_learn"))

    def _retrain(self, done_msg=""):
        def work():
            try:
                from train_model import train
                train(verbose=False)
                classifier.reload()
                msg = done_msg
            except Exception as e:
                msg = f"Could not update the AI model: {e}"
            self.after(0, lambda: self.set_status(msg))
        threading.Thread(target=work, daemon=True).start()

    def _ensure_model(self):
        if not classifier.MODEL_PATH.exists():
            self.set_status(self.t("getting_ready"))
            self._retrain(done_msg="")

    # -------------------------------------------------------------- history
    def _add_history(self, text, english, r):
        if not self.s["keep_history"]:
            return
        item = {"time": datetime.now().strftime("%d %b %Y, %I:%M %p"), "verdict": r["verdict"], "text": text}
        if english:
            item["english"] = english
        self.history.insert(0, item)
        self.history = self.history[:MAX_HISTORY]
        save_json(HISTORY_FILE, self.history)

    def open_history(self):
        HistoryWindow(self)

    def reopen(self, item):
        self.textbox.delete("1.0", "end")
        self.textbox.insert("1.0", item["text"])
        self.voice_pair = (item["text"], item["english"]) if item.get("english") else None
        self.check(from_history=True)

    # -------------------------------------------------------------- settings
    def drawer_width(self):
        return max(380, min(450, int(self.winfo_width() * .4)))

    def open_settings(self, tab=None):
        """Slide the settings panel in (or out again if it is already open)."""
        if self.drawer is not None:
            try:
                if self.drawer.winfo_exists():
                    if tab:
                        self.drawer.show(tab)
                    else:
                        self.drawer.close()
                    return
            except tk.TclError:
                pass
            self.drawer = None
        self.drawer = SettingsDrawer(self, tab or "me")
        self.drawer.slide_in()

    def open_language_picker(self):
        LanguagePicker(self)

    def _grab(self):
        from PIL import ImageGrab
        self.update_idletasks()
        self.update()
        x, y, w, h = self.winfo_rootx(), self.winfo_rooty(), self.winfo_width(), self.winfo_height()
        kw = {}
        if sys.platform.startswith("linux"):
            kw["xdisplay"] = os.environ.get("DISPLAY")
        return ImageGrab.grab(bbox=(x, y, x + w, y + h), **kw).convert("RGB")

    def _reveal(self, old):
        """Colour 'flood': the new look spreads out in a circle from the Settings button."""
        ov = None
        try:
            new = self._grab()
            if new.size != old.size:
                return
            w, h = new.size
            ox, oy = w - 110, 60
            far = math.hypot(max(ox, w - ox), max(oy, h - oy)) + 20
            ov = tk.Canvas(self, highlightthickness=0, bd=0)
            ov.place(x=0, y=0, relwidth=1, relheight=1)
            ov.lift()
            frames = 9
            for i in range(1, frames + 1):
                k = 1 - (1 - i / frames) ** 2.2
                r = far * k
                mask = Image.new("L", (w // 2, h // 2), 0)
                ImageDraw.Draw(mask).ellipse([(ox - r) / 2, (oy - r) / 2, (ox + r) / 2, (oy + r) / 2], fill=255)
                mask = mask.resize((w, h))
                ph = ImageTk.PhotoImage(Image.composite(new, old, mask))
                ov._ph = ph
                ov.delete("all")
                ov.create_image(0, 0, image=ph, anchor="nw")
                ov.update()
                time.sleep(.012)
        except Exception:
            pass
        finally:
            if ov is not None:
                try:
                    ov.destroy()
                except Exception:
                    pass

    def apply_settings(self, new_settings, reveal=False):
        """Save and rebuild the whole window with the new look and language."""
        snap = None
        if reveal and MOTIONS[self.s["motion"]] > 0:
            try:
                snap = self._grab()
            except Exception:
                snap = None
        self.s = new_settings
        save_json(SETTINGS_FILE, self.s)
        self.tr.set_language(self.s["language"])
        text = self.textbox.get("1.0", "end").strip()
        for w in self.winfo_children():
            if isinstance(w, ctk.CTkToplevel) or w is self.drawer:
                continue
            w.destroy()
        self._apply_look()
        self._build()
        if text:
            self.textbox.insert("1.0", text)
        if self.last_result:
            self.show_result(self.last_result)
        if self.drawer is not None:
            self.drawer.d = copy.deepcopy(self.s)
            self.drawer.reskin()
        self.update_idletasks()
        self._layout()
        if snap is not None:
            self._reveal(snap)


# ================================================================== language grid
def language_grid(parent, app, selected, on_pick, columns=5):
    grid = ctk.CTkFrame(parent, fg_color="transparent")
    tiles = {}

    def pick(code):
        for c, tile in tiles.items():
            tile.set_selected(c == code)
        on_pick(code)

    th = app.th
    for i, (code, english) in enumerate(LANGUAGES):
        tile = Tile(grid, app, command=lambda c=code: pick(c), selected=(code == selected))
        tile.grid(row=i // columns, column=i % columns, sticky="nsew", padx=6, pady=6)
        tile.add(ctk.CTkLabel(tile, text=native_name(code), font=app.f_head, text_color=th["ink"]),
                 padx=10, pady=(16, 0))
        tile.add(ctk.CTkLabel(tile, text=english, font=app.f_small, text_color=th["muted"]),
                 padx=10, pady=(0, 14))
        tiles[code] = tile
    for c in range(columns):
        grid.grid_columnconfigure(c, weight=1, uniform="l")
    return grid


class LanguagePicker(ctk.CTkToplevel):
    """Quick language switch from the header."""

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        th = app.th
        self.title(app.t("btn_language"))
        self.geometry(f"960x{380 + app.base * 6}")
        self.configure(fg_color=th["bg"])
        self.transient(app)
        self.after(150, lambda: app._safe_grab(self))
        ctk.CTkLabel(self, text="", image=icon("globe", 48, th["primary"])).pack(pady=(24, 4))
        ctk.CTkLabel(self, text=app.t("welcome_pick"), font=app.f_title, text_color=th["ink"]).pack(pady=(0, 12))
        language_grid(self, app, app.s["language"], self.pick).pack(fill="x", padx=22)

    def pick(self, code):
        s = copy.deepcopy(self.app.s)
        s["language"] = code
        app = self.app
        self.destroy()
        app.apply_settings(s)


# ================================================================== settings drawer
class SettingsDrawer(ctk.CTkFrame):
    """Settings slide in from the right edge of the main window (no new window).
    Every choice is applied to the home screen straight away."""
    TABS = [("me", "tab_me", "family"), ("voice", "tab_voice", "speaker"),
            ("look", "tab_look", "settings"), ("safety", "tab_safety", "shield")]
    LIVE = {"language", "theme", "accent", "font", "shape", "motion", "background", "text_size", "simple_mode"}

    def __init__(self, app, tab="me"):
        self.app = app
        self.dw = app.drawer_width()
        super().__init__(app, fg_color=app.th["bg"], corner_radius=0, border_width=0)
        self.d = copy.deepcopy(app.s)
        self.tab = tab
        self._name_entry = self._trusted_entry = None
        self._fam_entries = []
        self._closing = False
        self._construct()

    # ---- placement / animation
    def _geom(self):
        app = self.app
        app.update_idletasks()
        return app.stage.winfo_y(), max(300, app.stage.winfo_height()), app.winfo_width()

    def slide_in(self):
        y, h, W = self._geom()
        tk.Place.place_configure(self, x=W, y=y, width=self.dw, height=h)
        self.lift()
        self.app._layout()
        steps = 9 if MOTIONS[self.app.s["motion"]] > 0 else 1

        def go(i):
            try:
                if not self.winfo_exists():
                    return
                k = 1 - (1 - i / steps) ** 3
                tk.Place.place_configure(self, x=int(W - self.dw * k))
                if i < steps:
                    self.after(14, lambda: go(i + 1))
            except tk.TclError:
                pass
        go(1)

    def reposition(self):
        try:
            y, h, W = self._geom()
            tk.Place.place_configure(self, x=W - self.dw, y=y, height=h)
        except tk.TclError:
            pass

    def close(self):
        if self._closing:
            return
        self._closing = True
        self._collect()
        app = self.app
        final = copy.deepcopy(self.d)
        y, h, W = self._geom()
        steps = 8 if MOTIONS[app.s["motion"]] > 0 else 1

        def go(i):
            try:
                k = (i / steps) ** 3
                tk.Place.place_configure(self, x=int(W - self.dw + self.dw * k))
                if i < steps:
                    self.after(12, lambda: go(i + 1))
                    return
            except tk.TclError:
                pass
            app.drawer = None
            self.destroy()
            if final != app.s:
                app.apply_settings(final)
            else:
                app._layout()
            app.set_status(app.t("saved"))
        go(1)

    # ---- building
    def _construct(self, tab=None, scroll=0.0):
        app, th = self.app, self.app.th
        if tab:
            self.tab = tab
        self._name_entry = self._trusted_entry = None
        for w in self.winfo_children():
            w.destroy()
        self.configure(fg_color=th["bg"])
        ctk.CTkFrame(self, width=3, fg_color=th["primary"], corner_radius=0).pack(side="left", fill="y")
        main = ctk.CTkFrame(self, fg_color=th["bg"], corner_radius=0)
        main.pack(side="left", fill="both", expand=True)

        top = ctk.CTkFrame(main, fg_color=th["header"][0], corner_radius=0)
        top.pack(fill="x")
        ctk.CTkLabel(top, text="  " + app.t("settings_title"),
                     image=icon("settings", app.base + 10, th["header_ink"]), compound="left",
                     font=app.f_title, text_color=th["header_ink"]).pack(side="left", padx=18, pady=14)
        ctk.CTkButton(top, text="✕", width=46, height=46, corner_radius=23, font=app.f_head,
                      fg_color=mix(th["header"][0], th["header_ink"], .14),
                      hover_color=mix(th["header"][0], th["header_ink"], .28), text_color=th["header_ink"],
                      command=self.close).pack(side="right", padx=14)

        bar = ctk.CTkFrame(main, fg_color="transparent")
        bar.pack(fill="x", padx=14, pady=(12, 4))
        tabfont = ctk.CTkFont(family=app.fam, size=app.base - 2, weight="bold")
        self.tab_buttons = {}
        for i, (key, label, ic) in enumerate(self.TABS):
            b = ctk.CTkButton(bar, text=app.t(label), font=tabfont, height=app.base + 26, corner_radius=rad(14),
                              compound="left", border_width=2, command=lambda k=key: self.show(k))
            b.grid(row=i // 2, column=i % 2, sticky="ew", padx=4, pady=4)
            b._icon_name = ic
            self.tab_buttons[key] = b
        bar.grid_columnconfigure((0, 1), weight=1, uniform="t")

        bottom = ctk.CTkFrame(main, fg_color="transparent")
        bottom.pack(side="bottom", fill="x", padx=14, pady=12)
        ctk.CTkButton(bottom, text=app.t("btn_save"), image=icon("check", app.base + 4, th["on_primary"]),
                      compound="left", font=app.f_btn, height=app.base + 32, corner_radius=rad(16),
                      fg_color=th["primary"], hover_color=th["primary_hover"], text_color=th["on_primary"],
                      command=self.close).pack(fill="x")

        self.content = ctk.CTkScrollableFrame(main, fg_color=th["surface"], corner_radius=rad(18), border_width=2,
                                              border_color=th["border"], scrollbar_button_color=th["border"])
        self.content.pack(fill="both", expand=True, padx=14, pady=(4, 0))
        self.show(self.tab, scroll)

    def reskin(self):
        """Re-draw the panel after the look changed (keeps the tab and scroll position)."""
        try:
            y = self.content._parent_canvas.yview()[0]
        except Exception:
            y = 0.0
        self.dw = self.dw
        self._construct(scroll=y)
        self.lift()

    # ---- helpers
    @property
    def _wl(self):
        return self.dw - 100

    def _label(self, text, top=18):
        ctk.CTkLabel(self.content, text=text, font=self.app.f_head, text_color=self.app.th["ink"],
                     anchor="w", justify="left", wraplength=self._wl).pack(fill="x", padx=14, pady=(top, 6))

    def _hint(self, text):
        ctk.CTkLabel(self.content, text=text, font=self.app.f_small, text_color=self.app.th["muted"],
                     anchor="w", justify="left", wraplength=self._wl).pack(fill="x", padx=14, pady=(0, 6))

    def _entry(self, parent, value, placeholder=""):
        th = self.app.th
        e = ctk.CTkEntry(parent, font=self.app.f_body, height=self.app.base + 24, corner_radius=rad(12),
                         fg_color=th["input"], text_color=th["ink"], border_color=th["border"], border_width=2,
                         placeholder_text=placeholder, placeholder_text_color=th["muted"])
        if value:
            e.insert(0, value)
        return e

    def _switch(self, text, key):
        th = self.app.th
        var = ctk.BooleanVar(value=bool(self.d[key]))

        def changed():
            self.change(key, var.get())
        sw = ctk.CTkSwitch(self.content, text=text, font=self.app.f_body, text_color=th["ink"],
                           progress_color=th["primary"], button_color="#FFFFFF",
                           button_hover_color="#F0F0F0", fg_color=mix(th["border"], th["ink"], 0.25),
                           switch_width=62, switch_height=32, variable=var, command=changed)
        sw.pack(anchor="w", padx=14, pady=10)
        return sw

    def _collect(self):
        """Copy what's typed in the current tab into the draft."""
        try:
            if self._name_entry is not None and self._name_entry.winfo_exists():
                self.d["user_name"] = self._name_entry.get().strip()
                self.d["family"] = [{"name": n.get().strip(), "phone": p.get().strip()} for n, p in self._fam_entries]
            if self._trusted_entry is not None and self._trusted_entry.winfo_exists():
                self.d["trusted_words"] = [w.strip() for w in self._trusted_entry.get().split(",") if w.strip()]
        except Exception:
            pass

    def change(self, key, value):
        """A choice was made: update the draft and apply it to the home screen right away."""
        self._collect()
        self.d[key] = value
        live = key in self.LIVE
        self.after(20, lambda: self._commit(live, reveal=key in ("theme", "accent")))

    def _commit(self, live, reveal=False):
        try:
            if not self.winfo_exists() or self._closing:
                return
        except tk.TclError:
            return
        app = self.app
        new = copy.deepcopy(self.d)
        if live:
            app.apply_settings(new, reveal=reveal)         # rebuilds home + re-skins this panel
        else:
            app.s = new
            save_json(SETTINGS_FILE, app.s)

    def show(self, key, scroll=0.0):
        self._collect()
        self.tab = key
        self._name_entry = self._trusted_entry = None
        th = self.app.th
        if self.d != self.app.s:                           # typed text -> home screen
            self.app.s = copy.deepcopy(self.d)
            save_json(SETTINGS_FILE, self.app.s)
        for k, b in self.tab_buttons.items():
            sel = k == key
            b.configure(fg_color=th["primary"] if sel else th["surface"],
                        hover_color=th["primary_hover"] if sel else mix(th["surface"], th["primary"], 0.1),
                        text_color=th["on_primary"] if sel else th["ink"],
                        border_color=th["primary"] if sel else th["border"],
                        image=icon(b._icon_name, self.app.base + 4, th["on_primary"] if sel else th["primary"],
                                   th["primary"] if sel else th["surface"]))
        for w in self.content.winfo_children():
            w.destroy()
        getattr(self, f"_tab_{key}")()
        try:
            self.update_idletasks()
            self.content._parent_canvas.yview_moveto(scroll)
        except Exception:
            pass

    # ---- tabs
    def _tab_me(self):
        app = self.app
        self._label(app.t("lbl_name"), top=10)
        self._name_entry = self._entry(self.content, self.d["user_name"], app.t("hint_name"))
        self._name_entry.pack(fill="x", padx=14)
        self._label(app.t("lbl_family"), top=24)
        self._hint(app.t("welcome_family_hint"))
        self._fam_entries = []
        for m in self.d["family"]:
            box = ctk.CTkFrame(self.content, fg_color="transparent")
            box.pack(fill="x", padx=14, pady=6)
            n = self._entry(box, m.get("name", ""), app.t("lbl_fam_name"))
            n.pack(fill="x", pady=(0, 6))
            p = self._entry(box, m.get("phone", ""), app.t("lbl_fam_phone"))
            p.pack(fill="x")
            self._fam_entries.append((n, p))
        ctk.CTkFrame(self.content, fg_color="transparent", height=12).pack()

    def _tab_voice(self):
        app, th = self.app, self.app.th
        self._label(app.t("lbl_language"), top=10)
        language_grid(self.content, app, self.d["language"],
                      lambda c: self.change("language", c), columns=3).pack(fill="x", padx=6)
        self._label(app.t("lbl_voice"), top=22)
        Choice(self.content, app, [("female", app.t("voice_female")), ("male", app.t("voice_male"))],
               self.d["voice_gender"], lambda v: self.change("voice_gender", v)).pack(fill="x", padx=10)
        self._label(app.t("lbl_speed"), top=18)
        Choice(self.content, app, [("slow", app.t("speed_slow")), ("normal", app.t("speed_normal")),
                                   ("fast", app.t("speed_fast"))],
               self.d["voice_speed"], lambda v: self.change("voice_speed", v), columns=3).pack(fill="x", padx=10)
        ctk.CTkButton(self.content, text=app.t("btn_test_voice"), image=icon("speaker", app.base + 6, th["on_accent"]),
                      compound="left", font=app.f_btn_s, height=app.base + 30, corner_radius=rad(16),
                      fg_color=th["accent"], hover_color=th["accent_hover"], text_color=th["on_accent"],
                      command=self.test_voice).pack(fill="x", padx=14, pady=(14, 4))
        self._hint(app.t("voice_offline"))
        self._switch(app.t("lbl_autoread"), "auto_read")
        self._label(app.t("lbl_accuracy"), top=12)
        Choice(self.content, app, [("fast", app.t("acc_fast")), ("best", app.t("acc_best"))],
               self.d["accuracy"], lambda v: self.change("accuracy", v)).pack(fill="x", padx=10)
        ctk.CTkFrame(self.content, fg_color="transparent", height=12).pack()

    def test_voice(self):
        tr = Translator(self.d["language"])
        self.app.speaker.say(tr.t("test_voice_text"), lang=self.d["language"], gender=self.d["voice_gender"],
                             speed=self.d["voice_speed"], fallback_en=self.app.tr_en.t("test_voice_text"))

    def _tab_look(self):
        app, th = self.app, self.app.th
        self._label(app.t("lbl_theme"), top=10)
        grid = ctk.CTkFrame(self.content, fg_color="transparent")
        grid.pack(fill="x", padx=6)
        for i, name in enumerate(THEME_ORDER):
            tile = Tile(grid, app, command=lambda n=name: self.change("theme", n), selected=(name == self.d["theme"]))
            tile.grid(row=i // 2, column=i % 2, sticky="nsew", padx=5, pady=5)
            tile.add(ctk.CTkLabel(tile, text="", image=theme_preview(name, 150, 82)), padx=8, pady=(10, 4))
            label = app.t("theme_contrast") if name == "contrast" else SUITS[name]["name"]
            tile.add(ctk.CTkLabel(tile, text=label, font=app.f_bold, text_color=th["ink"]), pady=(0, 10))
        for c in range(2):
            grid.grid_columnconfigure(c, weight=1, uniform="th")

        # ---- accent colour
        self._label(app.t("lbl_accent"), top=22)
        arow = ctk.CTkFrame(self.content, fg_color="transparent")
        arow.pack(fill="x", padx=10)
        suit_col = get_theme(self.d["theme"])["primary"]
        cur = self.d["accent"] or ""

        def custom_accent():
            from tkinter import colorchooser
            rgb, hexv = colorchooser.askcolor(color=self.d["accent"] or suit_col, parent=self.app,
                                              title=app.t("lbl_accent"))
            if hexv:
                self.change("accent", hexv.lower())

        for i, col in enumerate([""] + ACCENT_CHOICES):
            shown = col or suit_col
            on = cur == col
            b = ctk.CTkButton(arow, text="A" if not col else "", width=44, height=44, corner_radius=22,
                              font=app.f_bold, text_color=get_theme(self.d["theme"])["on_primary"],
                              fg_color=shown, hover_color=shown,
                              border_width=4 if on else 2, border_color=th["ink"] if on else th["border"],
                              command=lambda c=col: self.change("accent", c))
            b.grid(row=i // 5, column=i % 5, padx=4, pady=4)
        ctk.CTkButton(arow, text="+", width=44, height=44, corner_radius=22, font=app.f_head,
                      fg_color=th["surface2"], hover_color=mix(th["surface2"], th["primary"], .15),
                      text_color=th["ink"], border_width=2, border_color=th["border"],
                      command=custom_accent).grid(row=2, column=0, padx=4, pady=4)
        self._hint(app.t("accent_hint"))

        # ---- font
        self._label(app.t("lbl_font"), top=16)
        Choice(self.content, app, [(k, app.t("font_clear") if k == "clear" else FONTS[k][0]) for k in FONT_ORDER],
               self.d["font"], lambda v: self.change("font", v), columns=2).pack(fill="x", padx=10)
        self._hint(app.t("font_note"))

        # ---- shape / motion / background / size
        self._label(app.t("lbl_shape"), top=18)
        Choice(self.content, app, [(k, app.t(f"shape_{k}")) for k in SHAPES], self.d["shape"],
               lambda v: self.change("shape", v), columns=3).pack(fill="x", padx=10)
        self._label(app.t("lbl_motion"), top=18)
        Choice(self.content, app, [(k, app.t(f"motion_{k}")) for k in MOTIONS], self.d["motion"],
               lambda v: self.change("motion", v), columns=3).pack(fill="x", padx=10)
        self._label(app.t("lbl_bg"), top=18)
        Choice(self.content, app, [(k, app.t(f"bg_{k}")) for k in BACKGROUNDS], self.d["background"],
               lambda v: self.change("background", v), columns=2).pack(fill="x", padx=10)
        self._label(app.t("lbl_textsize"), top=18)
        Choice(self.content, app, [(k, app.t(f"size_{k}")) for k in TEXT_SIZES], self.d["text_size"],
               lambda v: self.change("text_size", v), columns=2).pack(fill="x", padx=10)
        ctk.CTkLabel(self.content, text=app.t("preview_text"), text_color=th["ink"], anchor="w",
                     font=app.f_body, wraplength=self._wl, justify="left").pack(fill="x", padx=16, pady=(10, 4))
        self._switch(app.t("lbl_simple"), "simple_mode")
        ctk.CTkFrame(self.content, fg_color="transparent", height=12).pack()

    def _tab_safety(self):
        app, th = self.app, self.app.th
        ctk.CTkFrame(self.content, fg_color="transparent", height=4).pack()
        self._switch(app.t("lbl_alarm"), "alarm")
        self._switch(app.t("lbl_keep_history"), "keep_history")
        ctk.CTkButton(self.content, text=app.t("btn_clear_history"), image=icon("clear", app.base, VERDICT["SCAM"]["banner"]),
                      compound="left", font=app.f_btn_s, height=app.base + 26, corner_radius=rad(14),
                      fg_color=th["surface2"], hover_color=mix(th["surface2"], th["ink"], 0.08), text_color=th["ink"],
                      border_width=2, border_color=th["border"], command=self.clear_history
                      ).pack(fill="x", padx=14, pady=(4, 6))
        self._cleared = ctk.CTkLabel(self.content, text="", font=app.f_small, text_color=th["muted"])
        self._cleared.pack(anchor="w", padx=16)
        self._label(app.t("lbl_trusted"), top=16)
        self._hint(app.t("hint_trusted"))
        self._trusted_entry = self._entry(self.content, ", ".join(self.d["trusted_words"]))
        self._trusted_entry.pack(fill="x", padx=14, pady=(0, 16))

    def clear_history(self):
        self.app.history = []
        save_json(HISTORY_FILE, [])
        self._cleared.configure(text=self.app.t("history_cleared"))


# ================================================================== welcome wizard
class WelcomeWizard(ctk.CTkToplevel):
    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.d = copy.deepcopy(app.s)
        self.name = None
        self.title("ScamShield")
        self.geometry("980x760")
        self.configure(fg_color=app.th["bg"])
        self.transient(app)
        self.protocol("WM_DELETE_WINDOW", self.finish)
        self.after(150, lambda: app._safe_grab(self))
        self.page_language()

    def _clear(self):
        for w in self.winfo_children():
            w.destroy()
        self.name = None

    def _hero(self, title, sub):
        th = self.app.th
        hero = ctk.CTkFrame(self, fg_color=th["header"][0], corner_radius=0)
        hero.pack(fill="x")
        ctk.CTkLabel(hero, text="", image=icon("shield", 72, th["header_ink"], th["header"][0])).pack(pady=(24, 6))
        ctk.CTkLabel(hero, text=title, font=self.app.f_title, text_color=th["header_ink"]).pack()
        ctk.CTkLabel(hero, text=sub, font=self.app.f_body, text_color=th["header_ink"], wraplength=840).pack(pady=(2, 22))

    def _nav(self, back, next_text, next_cmd):
        th = self.app.th
        nav = ctk.CTkFrame(self, fg_color="transparent")
        nav.pack(side="bottom", fill="x", padx=30, pady=20)
        ctk.CTkButton(nav, text=next_text, font=self.app.f_btn, height=self.app.base + 40, width=240, corner_radius=rad(18),
                      fg_color=th["primary"], hover_color=th["primary_hover"], text_color=th["on_primary"],
                      command=next_cmd).pack(side="right")
        if back:
            ctk.CTkButton(nav, text=self.app.t("btn_back"), font=self.app.f_btn_s, height=self.app.base + 40, width=160,
                          corner_radius=rad(18), fg_color=th["surface2"], text_color=th["ink"],
                          hover_color=mix(th["surface2"], th["ink"], 0.08), border_width=2, border_color=th["border"],
                          command=back).pack(side="right", padx=12)

    def page_language(self):
        self._clear()
        app = self.app
        self._hero(app.t("welcome_title"), app.t("app_tagline"))
        self._nav(None, app.t("btn_next"), self.page_about)
        ctk.CTkLabel(self, text=app.t("welcome_pick"), font=app.f_head, text_color=app.th["ink"]).pack(pady=(22, 8))
        language_grid(self, app, self.d["language"], self._pick).pack(fill="x", padx=26)

    def _pick(self, code):
        self.d["language"] = code
        self.app.tr.set_language(code)   # the rest of the wizard uses this language
        self.after(10, self.page_language)

    def page_about(self):
        self._clear()
        app, th = self.app, self.app.th
        self._hero(app.t("welcome_title"), app.t("welcome_about"))
        self._nav(self.page_language, app.t("btn_start"), self.finish)
        body = ctk.CTkFrame(self, fg_color=th["surface"], corner_radius=rad(20), border_width=2, border_color=th["border"])
        body.pack(fill="x", padx=30, pady=20)
        ctk.CTkLabel(body, text=app.t("lbl_name"), font=app.f_head, text_color=th["ink"], anchor="w"
                     ).pack(fill="x", padx=24, pady=(20, 6))
        ent = dict(font=app.f_body, height=app.base + 30, corner_radius=rad(12), fg_color=th["input"], text_color=th["ink"],
                   border_color=th["border"], border_width=2, placeholder_text_color=th["muted"])
        name = ctk.CTkEntry(body, placeholder_text=app.t("hint_name"), **ent)
        name.pack(fill="x", padx=24)
        if self.d["user_name"]:
            name.insert(0, self.d["user_name"])
        ctk.CTkLabel(body, text=app.t("welcome_family_hint"), font=app.f_head, text_color=th["ink"], anchor="w",
                     justify="left", wraplength=840).pack(fill="x", padx=24, pady=(22, 6))
        row = ctk.CTkFrame(body, fg_color="transparent")
        row.pack(fill="x", padx=24, pady=(0, 22))
        self.fname = ctk.CTkEntry(row, placeholder_text=app.t("lbl_fam_name"), **ent)
        self.fname.pack(side="left", fill="x", expand=True, padx=(0, 10))
        self.fphone = ctk.CTkEntry(row, placeholder_text=app.t("lbl_fam_phone"), **ent)
        self.fphone.pack(side="left", fill="x", expand=True)
        first = self.d["family"][0]
        if first.get("name"):
            self.fname.insert(0, first["name"])
        if first.get("phone"):
            self.fphone.insert(0, first["phone"])
        self.name = name

    def finish(self):
        try:
            if self.name is not None and self.name.winfo_exists():
                self.d["user_name"] = self.name.get().strip()
                self.d["family"][0] = {"name": self.fname.get().strip(), "phone": self.fphone.get().strip()}
        except Exception:
            pass
        self.d["setup_done"] = True
        app = self.app
        self.destroy()
        app.apply_settings(self.d)


# ================================================================== history window
class HistoryWindow(ctk.CTkToplevel):
    def __init__(self, app):
        super().__init__(app)
        self.app = app
        th = app.th
        self.title(app.t("history_title"))
        self.geometry("920x740")
        self.configure(fg_color=th["bg"])
        self.transient(app)
        self.after(150, lambda: app._safe_grab(self))
        top = ctk.CTkFrame(self, fg_color=th["header"][0], corner_radius=0)
        top.pack(fill="x")
        ctk.CTkLabel(top, text="  " + app.t("history_title"), image=icon("history", app.base + 12, th["header_ink"]),
                     compound="left", font=app.f_title, text_color=th["header_ink"]).pack(side="left", padx=24, pady=16)
        lst = ctk.CTkScrollableFrame(self, fg_color=th["bg"], scrollbar_button_color=th["border"])
        lst.pack(fill="both", expand=True, padx=16, pady=12)
        if not app.history:
            ctk.CTkLabel(lst, text=app.t("history_empty"), font=app.f_body, text_color=th["muted"]).pack(pady=40)
        for item in app.history[:MAX_HISTORY]:
            v = item.get("verdict", "SAFE")
            if v not in VERDICT:
                continue
            vc = VERDICT[v]
            card = ctk.CTkFrame(lst, fg_color=th["surface"], corner_radius=rad(16), border_width=2, border_color=th["border"])
            card.pack(fill="x", pady=6, padx=6)
            ctk.CTkFrame(card, fg_color=vc["banner"], width=10, height=10, corner_radius=5).pack(side="left", fill="y", padx=(8, 0), pady=8)
            ctk.CTkButton(card, text=app.t("btn_open"), font=app.f_btn_s, width=120, height=app.base + 26, corner_radius=rad(12),
                          fg_color=th["primary"], hover_color=th["primary_hover"], text_color=th["on_primary"],
                          command=lambda it=item: (self.destroy(), app.reopen(it))).pack(side="right", padx=14)
            mid = ctk.CTkFrame(card, fg_color="transparent")
            mid.pack(side="left", fill="x", expand=True, padx=14, pady=10)
            head = ctk.CTkFrame(mid, fg_color="transparent")
            head.pack(fill="x")
            ctk.CTkLabel(head, text="  " + app.t(f"verdict_{v}"), image=icon(VERDICT_ICON[v], app.base + 4, vc["banner"], "#FFFFFF"),
                         compound="left", font=app.f_bold,
                         text_color=vc["banner"] if th["mode"] == "light" else th["ink"]).pack(side="left")
            ctk.CTkLabel(head, text=item.get("time", ""), font=app.f_small, text_color=th["muted"]).pack(side="left", padx=14)
            snippet = item.get("text", "").replace("\n", " ")
            ctk.CTkLabel(mid, text=snippet[:140] + ("…" if len(snippet) > 140 else ""), font=app.f_body,
                         text_color=th["ink"], anchor="w", justify="left", wraplength=600).pack(fill="x", pady=(4, 0))


def main():
    app = ScamShieldApp()
    app.mainloop()


if __name__ == "__main__":
    main()
