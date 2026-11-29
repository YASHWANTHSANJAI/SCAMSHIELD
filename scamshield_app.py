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
import csv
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
from PIL import Image, ImageDraw, ImageTk

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from engine import analyse                                   # noqa: E402
from engine import classifier                                # noqa: E402
from ui.i18n import LANGUAGES, Translator, native_name       # noqa: E402
from ui.icons import icon, pil_icon                          # noqa: E402
from ui.theme import (THEMES, THEME_ORDER, TEXT_SIZES, VERDICT,  # noqa: E402
                      font_family, get_theme, mix, verdict_soft)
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
    "theme": "royal",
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
        s["theme"] = "night" if str(data.get("theme", "")).lower() == "dark" else "royal"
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
                              corner_radius=14, border_width=2,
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
        super().__init__(master, corner_radius=16, border_width=3, **kw)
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
    """Colourful gradient banner with the logo, a greeting and big pill buttons."""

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
        self.bind("<Configure>", self._on_resize)

    def _on_resize(self, e):
        if abs(e.width - self._last_w) > 2:
            self._last_w = e.width
            self.redraw()

    def redraw(self):
        app, th = self.app, self.app.th
        w, h = max(self.winfo_width(), 400), self.h
        self.delete("all")
        self._imgs.clear()

        # gradient + soft decorative circles
        c1, c2 = th["header"]
        mask = Image.linear_gradient("L").rotate(90).resize((w, h))
        img = Image.composite(Image.new("RGB", (w, h), _rgb(c2)), Image.new("RGB", (w, h), _rgb(c1)), mask)
        over = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(over)
        d.ellipse([w - 300, -170, w + 120, 250], fill=(255, 255, 255, 26))
        d.ellipse([w - 520, h - 70, w - 300, h + 150], fill=(255, 255, 255, 16))
        d.ellipse([-90, h - 60, 120, h + 150], fill=(255, 255, 255, 14))
        img = Image.alpha_composite(img.convert("RGBA"), over)

        # logo badge
        y0 = 22
        badge = self.pill_h + 6
        light = th["mode"] == "light"
        bd = ImageDraw.Draw(img)
        bd.ellipse([24, y0 - 3, 24 + badge, y0 - 3 + badge],
                   fill=(255, 255, 255, 255) if light else _rgb(th["header_ink"]) + (255,))
        logo = pil_icon("shield", badge - 14, th["primary"] if light else th["header"][0],
                        "#FFFFFF" if light else th["header_ink"])
        img.alpha_composite(logo, (24 + 7, y0 - 3 + 7))
        bg = ImageTk.PhotoImage(img)
        self._imgs.append(bg)
        self.create_image(0, 0, image=bg, anchor="nw")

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
        shape = round_rect(self, x1, top, x2, y2, self.pill_h / 2, fill=base_fill, outline=outline, width=2, tags=tag)
        ic = ImageTk.PhotoImage(pil_icon(icon_name, isz, th["header_ink"]))
        self._imgs.append(ic)
        self.create_image(x1 + 18, top + self.pill_h / 2, image=ic, anchor="w", tags=tag)
        self.create_text(x1 + 18 + isz + 10, top + self.pill_h / 2, text=label, font=self.f_pill,
                         fill=th["header_ink"], anchor="w", tags=tag)
        self.tag_bind(tag, "<Button-1>", lambda e: cmd())
        self.tag_bind(tag, "<Enter>", lambda e: (self.itemconfigure(shape, fill=hover_fill), self.configure(cursor="hand2")))
        self.tag_bind(tag, "<Leave>", lambda e: (self.itemconfigure(shape, fill=base_fill), self.configure(cursor="")))
        return x1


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
        self.th = get_theme(self.s["theme"])
        ctk.set_appearance_mode(self.th["mode"])
        self.configure(fg_color=self.th["bg"])
        self.fam = font_family()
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
        label.configure(wraplength=max(240, self.winfo_width() - margin))
        return label

    def _on_resize(self, e):
        if e.widget is not self:
            return
        if self._wrap_job:
            self.after_cancel(self._wrap_job)
        self._wrap_job = self.after(120, self._rewrap)

    def _rewrap(self):
        w = self.winfo_width()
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

        self.body = ctk.CTkScrollableFrame(self, fg_color=th["bg"], corner_radius=0,
                                           scrollbar_button_color=th["border"],
                                           scrollbar_button_hover_color=mix(th["border"], th["ink"], 0.2))
        self.body.pack(fill="both", expand=True)

        self._build_input_card()
        self._build_check_button()
        self.result_holder = ctk.CTkFrame(self.body, fg_color="transparent")
        self.result_holder.pack(fill="x", padx=26, pady=(0, 24))
        self.after(150, self._rewrap)

    def _card(self, parent=None):
        th = self.th
        return ctk.CTkFrame(parent or self.body, fg_color=th["surface"], corner_radius=22,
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
                                      border_color=th["border"], corner_radius=16,
                                      scrollbar_button_color=th["border"])
        self.textbox.pack(fill="x", padx=24, pady=(10, 12))

        row = ctk.CTkFrame(card, fg_color="transparent")
        row.pack(fill="x", padx=24, pady=(0, 6))
        row.grid_columnconfigure(0, weight=3, uniform="r")
        row.grid_columnconfigure((1, 2), weight=2, uniform="r")
        h = self.base + 40
        self.speak_btn = ctk.CTkButton(row, text=self.t("btn_speak"), image=icon("mic", self.base + 10, th["on_accent"]),
                                       compound="left", font=self.f_btn, height=h, corner_radius=h // 2,
                                       fg_color=th["accent"], hover_color=th["accent_hover"],
                                       text_color=th["on_accent"], command=self.toggle_listen)
        self.speak_btn.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        soft = dict(font=self.f_btn, height=h, corner_radius=h // 2, fg_color=th["surface2"],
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
            compound="left", font=self.f_check, height=h, corner_radius=22,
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

        card = ctk.CTkFrame(self.result_holder, fg_color=soft, corner_radius=24,
                            border_width=3, border_color=vc["banner"])
        card.pack(fill="x")

        # --- verdict banner
        banner = ctk.CTkFrame(card, fg_color=vc["banner"], corner_radius=20)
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
        btn = dict(font=self.f_btn_s, height=h, corner_radius=16, compound="left",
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
            small = dict(font=self.f_small, height=self.base + 22, corner_radius=12, fg_color="transparent",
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
            SettingsWindow(self, tab="me")
            return
        if len(members) == 1:
            self._whatsapp(members[0])
            return
        win = self._dialog(self.t("pick_family"), 560, 170 + (self.base + 50) * len(members))
        ctk.CTkLabel(win, text=self.t("pick_family"), font=self.f_head, text_color=self.th["ink"]).pack(pady=(26, 14))
        for m in members:
            ctk.CTkButton(win, text=m["name"] or m["phone"], image=icon("family", self.base + 6, "#FFFFFF"),
                          compound="left", font=self.f_btn, height=self.base + 40, corner_radius=16,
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
        ctk.CTkButton(win, text=self.t("open_site"), font=self.f_btn, height=self.base + 40, corner_radius=16,
                      fg_color=th["primary"], hover_color=th["primary_hover"], text_color=th["on_primary"],
                      command=lambda: webbrowser.open("https://cybercrime.gov.in")).pack(fill="x", padx=60, pady=4)
        ctk.CTkButton(win, text=self.t("btn_close"), font=self.f_body, height=self.base + 30, corner_radius=16,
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
    def open_settings(self):
        SettingsWindow(self)

    def open_language_picker(self):
        LanguagePicker(self)

    def apply_settings(self, new_settings):
        """Save and rebuild the whole window with the new look and language."""
        self.s = new_settings
        save_json(SETTINGS_FILE, self.s)
        self.tr.set_language(self.s["language"])
        text = self.textbox.get("1.0", "end").strip()
        for w in self.winfo_children():
            if not isinstance(w, ctk.CTkToplevel):
                w.destroy()
        self._apply_look()
        self._build()
        if text:
            self.textbox.insert("1.0", text)
        if self.last_result:
            self.show_result(self.last_result)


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


# ================================================================== settings window
class SettingsWindow(ctk.CTkToplevel):
    TABS = [("me", "tab_me", "family"), ("voice", "tab_voice", "speaker"),
            ("look", "tab_look", "settings"), ("safety", "tab_safety", "shield")]

    def __init__(self, app, tab="me"):
        super().__init__(app)
        self.app = app
        self.d = copy.deepcopy(app.s)       # draft: only applied on Save
        self._name_entry = self._trusted_entry = None
        th = app.th
        self.title(app.t("settings_title"))
        self.geometry("1000x820")
        self.minsize(840, 600)
        self.configure(fg_color=th["bg"])
        self.transient(app)
        self.after(150, lambda: app._safe_grab(self))

        top = ctk.CTkFrame(self, fg_color=th["header"][0], corner_radius=0)
        top.pack(fill="x")
        ctk.CTkLabel(top, text="  " + app.t("settings_title"), image=icon("settings", app.base + 12, th["header_ink"]),
                     compound="left", font=app.f_title, text_color=th["header_ink"]
                     ).pack(side="left", padx=24, pady=16)

        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.pack(fill="x", padx=20, pady=(16, 6))
        self.tab_buttons = {}
        for i, (key, label, ic) in enumerate(self.TABS):
            b = ctk.CTkButton(bar, text=app.t(label), font=app.f_btn_s, height=app.base + 32, corner_radius=14,
                              compound="left", border_width=2, command=lambda k=key: self.show(k))
            b.grid(row=0, column=i, sticky="ew", padx=4)
            b._icon_name = ic
            self.tab_buttons[key] = b
            bar.grid_columnconfigure(i, weight=1, uniform="t")

        bottom = ctk.CTkFrame(self, fg_color="transparent")
        bottom.pack(side="bottom", fill="x", padx=24, pady=16)
        ctk.CTkButton(bottom, text=app.t("btn_save"), image=icon("check", app.base + 4, th["on_primary"]),
                      compound="left", font=app.f_btn, height=app.base + 38, width=220, corner_radius=16,
                      fg_color=th["primary"], hover_color=th["primary_hover"], text_color=th["on_primary"],
                      command=self.save).pack(side="right")
        ctk.CTkButton(bottom, text=app.t("btn_cancel"), font=app.f_btn_s, height=app.base + 38, width=170,
                      corner_radius=16, fg_color=th["surface2"], hover_color=mix(th["surface2"], th["ink"], 0.08),
                      text_color=th["ink"], border_width=2, border_color=th["border"],
                      command=self.destroy).pack(side="right", padx=12)

        self.content = ctk.CTkScrollableFrame(self, fg_color=th["surface"], corner_radius=20, border_width=2,
                                              border_color=th["border"], scrollbar_button_color=th["border"])
        self.content.pack(fill="both", expand=True, padx=24, pady=(6, 0))
        self.show(tab)

    # ---- helpers
    def _label(self, text, top=18):
        ctk.CTkLabel(self.content, text=text, font=self.app.f_head, text_color=self.app.th["ink"],
                     anchor="w", justify="left", wraplength=840).pack(fill="x", padx=24, pady=(top, 6))

    def _hint(self, text):
        ctk.CTkLabel(self.content, text=text, font=self.app.f_small, text_color=self.app.th["muted"],
                     anchor="w", justify="left", wraplength=840).pack(fill="x", padx=24, pady=(0, 6))

    def _entry(self, parent, value, placeholder=""):
        th = self.app.th
        e = ctk.CTkEntry(parent, font=self.app.f_body, height=self.app.base + 28, corner_radius=12,
                         fg_color=th["input"], text_color=th["ink"], border_color=th["border"], border_width=2,
                         placeholder_text=placeholder, placeholder_text_color=th["muted"])
        if value:
            e.insert(0, value)
        return e

    def _switch(self, text, key):
        th = self.app.th
        var = ctk.BooleanVar(value=bool(self.d[key]))
        sw = ctk.CTkSwitch(self.content, text=text, font=self.app.f_body, text_color=th["ink"],
                           progress_color=th["primary"], button_color="#FFFFFF",
                           button_hover_color="#F0F0F0", fg_color=mix(th["border"], th["ink"], 0.25),
                           switch_width=62, switch_height=32, variable=var,
                           command=lambda: self.d.__setitem__(key, var.get()))
        sw.pack(anchor="w", padx=24, pady=10)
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

    def show(self, key):
        self._collect()
        self._name_entry = self._trusted_entry = None
        th = self.app.th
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
            self.content._parent_canvas.yview_moveto(0)
        except Exception:
            pass

    # ---- tabs
    def _tab_me(self):
        app = self.app
        self._label(app.t("lbl_name"))
        self._name_entry = self._entry(self.content, self.d["user_name"], app.t("hint_name"))
        self._name_entry.pack(fill="x", padx=24)
        self._label(app.t("lbl_family"), top=26)
        self._hint(app.t("welcome_family_hint"))
        self._fam_entries = []
        for m in self.d["family"]:
            row = ctk.CTkFrame(self.content, fg_color="transparent")
            row.pack(fill="x", padx=24, pady=6)
            ctk.CTkLabel(row, text="", image=icon("family", app.base + 8, app.th["primary"])).pack(side="left", padx=(0, 10))
            n = self._entry(row, m.get("name", ""), app.t("lbl_fam_name"))
            n.pack(side="left", fill="x", expand=True, padx=(0, 10))
            p = self._entry(row, m.get("phone", ""), app.t("lbl_fam_phone"))
            p.pack(side="left", fill="x", expand=True)
            self._fam_entries.append((n, p))
        ctk.CTkFrame(self.content, fg_color="transparent", height=16).pack()

    def _tab_voice(self):
        app, th = self.app, self.app.th
        self._label(app.t("lbl_language"))
        language_grid(self.content, app, self.d["language"],
                      lambda c: self.d.__setitem__("language", c)).pack(fill="x", padx=18)
        self._label(app.t("lbl_voice"), top=24)
        Choice(self.content, app, [("female", app.t("voice_female")), ("male", app.t("voice_male"))],
               self.d["voice_gender"], lambda v: self.d.__setitem__("voice_gender", v)).pack(fill="x", padx=20)
        self._label(app.t("lbl_speed"), top=20)
        Choice(self.content, app, [("slow", app.t("speed_slow")), ("normal", app.t("speed_normal")),
                                   ("fast", app.t("speed_fast"))],
               self.d["voice_speed"], lambda v: self.d.__setitem__("voice_speed", v)).pack(fill="x", padx=20)
        ctk.CTkButton(self.content, text=app.t("btn_test_voice"), image=icon("speaker", app.base + 6, th["on_accent"]),
                      compound="left", font=app.f_btn_s, height=app.base + 36, corner_radius=16, width=260,
                      fg_color=th["accent"], hover_color=th["accent_hover"], text_color=th["on_accent"],
                      command=self.test_voice).pack(anchor="w", padx=24, pady=(16, 4))
        self._hint(app.t("voice_offline"))
        self._switch(app.t("lbl_autoread"), "auto_read")
        self._label(app.t("lbl_accuracy"), top=16)
        Choice(self.content, app, [("fast", app.t("acc_fast")), ("best", app.t("acc_best"))],
               self.d["accuracy"], lambda v: self.d.__setitem__("accuracy", v)).pack(fill="x", padx=20)
        ctk.CTkFrame(self.content, fg_color="transparent", height=16).pack()

    def test_voice(self):
        tr = Translator(self.d["language"])
        self.app.speaker.say(tr.t("test_voice_text"), lang=self.d["language"], gender=self.d["voice_gender"],
                             speed=self.d["voice_speed"], fallback_en=self.app.tr_en.t("test_voice_text"))

    def _tab_look(self):
        app, th = self.app, self.app.th
        self._label(app.t("lbl_theme"))
        grid = ctk.CTkFrame(self.content, fg_color="transparent")
        grid.pack(fill="x", padx=18)
        tiles = {}

        def pick(name):
            self.d["theme"] = name
            for n, t in tiles.items():
                t.set_selected(n == name)

        for i, name in enumerate(THEME_ORDER):
            tile = Tile(grid, app, command=lambda n=name: pick(n), selected=(name == self.d["theme"]))
            tile.grid(row=i // 3, column=i % 3, sticky="nsew", padx=6, pady=6)
            tile.add(ctk.CTkLabel(tile, text="", image=theme_preview(name)), padx=12, pady=(12, 4))
            tile.add(ctk.CTkLabel(tile, text=app.t(f"theme_{name}"), font=app.f_bold, text_color=th["ink"]),
                     pady=(0, 12))
            tiles[name] = tile
        for c in range(3):
            grid.grid_columnconfigure(c, weight=1, uniform="th")

        self._label(app.t("lbl_textsize"), top=24)
        preview = ctk.CTkLabel(self.content, text=app.t("preview_text"), text_color=th["ink"], anchor="w",
                               font=ctk.CTkFont(family=app.fam, size=TEXT_SIZES[self.d["text_size"]]))

        def size_changed(v):
            self.d["text_size"] = v
            preview.configure(font=ctk.CTkFont(family=app.fam, size=TEXT_SIZES[v]))

        Choice(self.content, app, [(k, app.t(f"size_{k}")) for k in TEXT_SIZES], self.d["text_size"],
               size_changed).pack(fill="x", padx=20)
        preview.pack(fill="x", padx=26, pady=(10, 4))
        self._switch(app.t("lbl_simple"), "simple_mode")
        ctk.CTkFrame(self.content, fg_color="transparent", height=16).pack()

    def _tab_safety(self):
        app, th = self.app, self.app.th
        ctk.CTkFrame(self.content, fg_color="transparent", height=8).pack()
        self._switch(app.t("lbl_alarm"), "alarm")
        self._switch(app.t("lbl_keep_history"), "keep_history")
        ctk.CTkButton(self.content, text=app.t("btn_clear_history"), image=icon("clear", app.base, VERDICT["SCAM"]["banner"]),
                      compound="left", font=app.f_btn_s, height=app.base + 30, corner_radius=14, width=240,
                      fg_color=th["surface2"], hover_color=mix(th["surface2"], th["ink"], 0.08), text_color=th["ink"],
                      border_width=2, border_color=th["border"], command=self.clear_history
                      ).pack(anchor="w", padx=24, pady=(4, 6))
        self._cleared = ctk.CTkLabel(self.content, text="", font=app.f_small, text_color=th["muted"])
        self._cleared.pack(anchor="w", padx=26)
        self._label(app.t("lbl_trusted"), top=20)
        self._hint(app.t("hint_trusted"))
        self._trusted_entry = self._entry(self.content, ", ".join(self.d["trusted_words"]))
        self._trusted_entry.pack(fill="x", padx=24, pady=(0, 20))

    def clear_history(self):
        self.app.history = []
        save_json(HISTORY_FILE, [])
        self._cleared.configure(text=self.app.t("history_cleared"))

    def save(self):
        self._collect()
        app = self.app
        self.destroy()
        app.apply_settings(self.d)
        app.set_status(app.t("saved"))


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
        ctk.CTkButton(nav, text=next_text, font=self.app.f_btn, height=self.app.base + 40, width=240, corner_radius=18,
                      fg_color=th["primary"], hover_color=th["primary_hover"], text_color=th["on_primary"],
                      command=next_cmd).pack(side="right")
        if back:
            ctk.CTkButton(nav, text=self.app.t("btn_back"), font=self.app.f_btn_s, height=self.app.base + 40, width=160,
                          corner_radius=18, fg_color=th["surface2"], text_color=th["ink"],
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
        body = ctk.CTkFrame(self, fg_color=th["surface"], corner_radius=20, border_width=2, border_color=th["border"])
        body.pack(fill="x", padx=30, pady=20)
        ctk.CTkLabel(body, text=app.t("lbl_name"), font=app.f_head, text_color=th["ink"], anchor="w"
                     ).pack(fill="x", padx=24, pady=(20, 6))
        ent = dict(font=app.f_body, height=app.base + 30, corner_radius=12, fg_color=th["input"], text_color=th["ink"],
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
            card = ctk.CTkFrame(lst, fg_color=th["surface"], corner_radius=16, border_width=2, border_color=th["border"])
            card.pack(fill="x", pady=6, padx=6)
            ctk.CTkFrame(card, fg_color=vc["banner"], width=10, height=10, corner_radius=5).pack(side="left", fill="y", padx=(8, 0), pady=8)
            ctk.CTkButton(card, text=app.t("btn_open"), font=app.f_btn_s, width=120, height=app.base + 26, corner_radius=12,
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
