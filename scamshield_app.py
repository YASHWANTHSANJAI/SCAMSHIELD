"""
ScamShield - desktop app (v2)

Double-click "Start ScamShield.bat", or run:
    python scamshield_app.py

What the user does:
  1. Paste the message (or press "Speak" and read it out)
  2. Press "Check this message"
  3. ScamShield shows SAFE / BE CAREFUL / SCAM in big colours and reads the answer aloud
  4. One tap to ask a family member on WhatsApp, or to report to 1930
"""

import csv
import json
import sys
import threading
import webbrowser
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

import customtkinter as ctk
import tkinter as tk

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from engine import analyse                       # noqa: E402
from engine import classifier                    # noqa: E402

USER_DIR = ROOT / "user_data"
USER_DIR.mkdir(exist_ok=True)
SETTINGS_FILE = USER_DIR / "settings.json"
HISTORY_FILE = USER_DIR / "history.json"
FEEDBACK_FILE = USER_DIR / "feedback.csv"

DEFAULT_SETTINGS = {
    "user_name": "",
    "family_name": "",
    "family_phone": "",
    "language": "English",
    "speech_rate": 145,
    "text_size": "Large",
    "auto_speak": True,
    "theme": "Light",
    "trusted_words": [],
    "first_run_done": False,
}

LANG_CODES = {"English": "en", "Tamil": "ta", "Hindi": "hi"}
TEXT_SIZES = {"Large": 18, "Extra large": 22}

# ------------------------------------------------------------------ colours
# (light, dark) pairs - customtkinter switches automatically
BG = ("#F5F1EA", "#121212")
CARD = ("#FFFFFF", "#1E1E1E")
INK = ("#1B1A18", "#F2F2F2")
MUTED = ("#5E5A55", "#B5B5B5")
LINE = ("#E4DED3", "#333333")
PRIMARY = ("#1E4D8C", "#4C8DE0")
PRIMARY_HOVER = ("#163A6B", "#3A75C2")
SOFT_BTN = ("#ECE6DB", "#2A2A2A")
SOFT_HOVER = ("#E0D8CA", "#363636")

SEG_STYLE = dict(selected_color=PRIMARY, selected_hover_color=PRIMARY_HOVER,
                 unselected_color=("#6F6A62", "#3A3A3A"), unselected_hover_color=("#5C5750", "#474747"),
                 text_color="#FFFFFF", corner_radius=12)

VERDICT_STYLE = {
    "SCAM": {"title": "SCAM - Do not reply", "icon": "⛔", "fg": ("#B71C1C", "#FF6B6B"),
             "bg": ("#FDECEA", "#3A1414"), "border": ("#E57373", "#8B2C2C")},
    "SUSPICIOUS": {"title": "BE CAREFUL", "icon": "⚠", "fg": ("#8A4B00", "#FFB547"),
                   "bg": ("#FFF3DF", "#3A2A10"), "border": ("#F0B35A", "#8A6420")},
    "SAFE": {"title": "LOOKS SAFE", "icon": "✔", "fg": ("#1B5E20", "#6FD47A"),
             "bg": ("#E8F5E9", "#13301A"), "border": ("#81C784", "#2E6B37")},
}


# ------------------------------------------------------------------ storage
def load_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(default, dict):
            merged = dict(default)
            merged.update(data)
            return merged
        return data
    except Exception:
        return json.loads(json.dumps(default))


def save_json(path, data):
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"Could not save {path.name}: {e}")


def load_feedback():
    marks = {}
    if FEEDBACK_FILE.exists():
        with open(FEEDBACK_FILE, encoding="utf-8") as f:
            for row in csv.DictReader(f):
                marks[row["text"].strip().lower()] = row["label"]
    return marks


def time_greeting():
    h = datetime.now().hour
    return "Good morning" if h < 12 else "Good afternoon" if h < 17 else "Good evening"


# ------------------------------------------------------------------ shield logo
def draw_shield(canvas, size, color, check_color="#FFFFFF"):
    s = size
    canvas.delete("all")
    pts = [s * 0.5, s * 0.04, s * 0.92, s * 0.2, s * 0.88, s * 0.58,
           s * 0.5, s * 0.97, s * 0.12, s * 0.58, s * 0.08, s * 0.2]
    canvas.create_polygon(pts, fill=color, outline=color, smooth=False)
    canvas.create_line(s * 0.3, s * 0.5, s * 0.45, s * 0.65, s * 0.72, s * 0.35,
                       fill=check_color, width=max(3, int(s * 0.09)), capstyle="round", joinstyle="round")


# ================================================================== APP
class ScamShieldApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.settings = load_json(SETTINGS_FILE, DEFAULT_SETTINGS)
        self.history = load_json(HISTORY_FILE, [])
        self.feedback = load_feedback()
        self.last_result = None
        self.last_text = ""
        self.recorder = None
        self.speaker = None
        self.listening = False

        ctk.set_appearance_mode(self.settings["theme"])
        self.title("ScamShield - Is this message a scam?")
        self.geometry("980x860")
        self.minsize(760, 640)
        self.configure(fg_color=BG)
        icon = ROOT / "assets" / "scamshield.ico"
        if sys.platform == "win32" and icon.exists():
            try:
                self.iconbitmap(str(icon))
            except Exception:
                pass

        self._make_fonts()
        self._build()
        self._init_voice()
        self._ensure_model()

        if not self.settings["first_run_done"]:
            self.after(400, lambda: SettingsWindow(self, first_run=True))

    # -------------------------------------------------------------- fonts
    def _make_fonts(self):
        base = TEXT_SIZES.get(self.settings["text_size"], 18)
        fam = "Segoe UI" if sys.platform == "win32" else "DejaVu Sans"
        self.f_body = ctk.CTkFont(fam, base)
        self.f_bold = ctk.CTkFont(fam, base, "bold")
        self.f_small = ctk.CTkFont(fam, base - 3)
        self.f_title = ctk.CTkFont(fam, base + 12, "bold")
        self.f_head = ctk.CTkFont(fam, base + 4, "bold")
        self.f_btn = ctk.CTkFont(fam, base + 2, "bold")
        self.f_big = ctk.CTkFont(fam, base + 18, "bold")
        self.f_input = ctk.CTkFont(fam, base + 1)

    # -------------------------------------------------------------- layout
    def _build(self):
        self.scroll = ctk.CTkScrollableFrame(self, fg_color=BG)
        self.scroll.pack(fill="both", expand=True)
        wrap = ctk.CTkFrame(self.scroll, fg_color="transparent")
        wrap.pack(fill="x", padx=28, pady=(18, 24))
        self.wrap = wrap

        # ---- header
        header = ctk.CTkFrame(wrap, fg_color="transparent")
        header.pack(fill="x", pady=(0, 14))
        self.logo = tk.Canvas(header, width=58, height=58, highlightthickness=0,
                              bg=self._c(BG))
        self.logo.pack(side="left")
        draw_shield(self.logo, 58, self._c(PRIMARY))
        titles = ctk.CTkFrame(header, fg_color="transparent")
        titles.pack(side="left", padx=12)
        ctk.CTkLabel(titles, text="ScamShield", font=self.f_title, text_color=INK).pack(anchor="w")
        self.greet = ctk.CTkLabel(titles, text="", font=self.f_body, text_color=MUTED)
        self.greet.pack(anchor="w")
        self._update_greeting()

        ctk.CTkButton(header, text="⚙  Settings", font=self.f_bold, height=50, width=150,
                      fg_color=SOFT_BTN, hover_color=SOFT_HOVER, text_color=INK, corner_radius=14,
                      command=lambda: SettingsWindow(self)).pack(side="right")
        ctk.CTkButton(header, text="🕘  History", font=self.f_bold, height=50, width=150,
                      fg_color=SOFT_BTN, hover_color=SOFT_HOVER, text_color=INK, corner_radius=14,
                      command=lambda: HistoryWindow(self)).pack(side="right", padx=10)

        # ---- step 1: the message
        card = self._card(wrap)
        ctk.CTkLabel(card, text="1.  Show me the message", font=self.f_head,
                     text_color=INK).pack(anchor="w", padx=24, pady=(20, 4))
        ctk.CTkLabel(card, text="Paste the SMS, WhatsApp message or email, or press Speak and read it out.",
                     font=self.f_small, text_color=MUTED, wraplength=820, justify="left"
                     ).pack(anchor="w", padx=24, pady=(0, 12))

        self.textbox = ctk.CTkTextbox(card, height=170, font=self.f_input, corner_radius=14,
                                      border_width=2, border_color=LINE, fg_color=BG,
                                      text_color=INK, wrap="word")
        self.textbox.pack(fill="x", padx=24)

        row = ctk.CTkFrame(card, fg_color="transparent")
        row.pack(fill="x", padx=24, pady=(14, 22))
        row.grid_columnconfigure((0, 1, 2), weight=1, uniform="b")
        self.paste_btn = self._soft_button(row, "📋  Paste message", self.paste)
        self.paste_btn.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        self.speak_btn = self._soft_button(row, "🎤  Speak message", self.toggle_listen)
        self.speak_btn.grid(row=0, column=1, sticky="ew", padx=8)
        self._soft_button(row, "✖  Clear", self.clear).grid(row=0, column=2, sticky="ew", padx=(8, 0))

        # ---- step 2: check
        self.check_btn = ctk.CTkButton(wrap, text="🔍   Check this message", font=self.f_big,
                                       height=84, corner_radius=18, fg_color=PRIMARY,
                                       hover_color=PRIMARY_HOVER, text_color="#FFFFFF",
                                       command=self.check)
        self.check_btn.pack(fill="x", pady=16)

        self.status = ctk.CTkLabel(wrap, text="", font=self.f_body, text_color=MUTED)
        self.status.pack(fill="x")

        # ---- step 3: result (filled in later)
        self.result_holder = ctk.CTkFrame(wrap, fg_color="transparent")
        self.result_holder.pack(fill="x", pady=(8, 0))

        # ---- footer
        foot = ctk.CTkFrame(wrap, fg_color="transparent")
        foot.pack(fill="x", pady=(18, 0))
        ctk.CTkLabel(foot, text="Lost money or shared your OTP?  Call 1930 (free cyber crime helpline) "
                                "or visit cybercrime.gov.in", font=self.f_small, text_color=MUTED,
                     wraplength=900, justify="left").pack(anchor="w")

    def _card(self, parent):
        card = ctk.CTkFrame(parent, fg_color=CARD, corner_radius=20, border_width=1, border_color=LINE)
        card.pack(fill="x")
        return card

    def _soft_button(self, parent, text, cmd):
        return ctk.CTkButton(parent, text=text, font=self.f_btn, height=64, corner_radius=14,
                             fg_color=SOFT_BTN, hover_color=SOFT_HOVER, text_color=INK, command=cmd)

    def _c(self, pair):
        return pair[1] if ctk.get_appearance_mode() == "Dark" else pair[0]

    def _update_greeting(self):
        name = self.settings["user_name"]
        self.greet.configure(text=f"{time_greeting()}{', ' + name if name else ''}. "
                                  "Let's check if a message is safe.")

    def set_status(self, text):
        self.status.configure(text=text)

    # -------------------------------------------------------------- voice
    def _init_voice(self):
        try:
            from voice.speech import Speaker
            self.speaker = Speaker(rate=int(self.settings["speech_rate"]))
        except Exception as e:
            print(f"(Speaker not available: {e})")

    def speak(self, text):
        if self.speaker:
            self.speaker.rate = int(self.settings["speech_rate"])
            self.speaker.say(text)

    def toggle_listen(self):
        if self.listening:
            self._stop_listen()
        else:
            self._start_listen()

    def _start_listen(self):
        try:
            from voice.speech import Recorder
            if self.speaker:
                self.speaker.stop()
            self.recorder = Recorder()
            self.recorder.start()
        except Exception as e:
            self.set_status(f"Microphone not available: {e}")
            return
        self.listening = True
        self.speak_btn.configure(text="⏹  Stop - I'm done", fg_color=("#C62828", "#B33A3A"),
                                 hover_color=("#A31F1F", "#992F2F"), text_color="#FFFFFF")
        self._pulse()

    def _pulse(self):
        if not self.listening:
            return
        lvl = self.recorder.level if self.recorder else 0
        bars = "▮" * (1 + int(lvl * 10))
        self.set_status(f"🎤  Listening... read the message aloud, then press Stop.   {bars}")
        self.after(150, self._pulse)

    def _stop_listen(self):
        self.listening = False
        self.speak_btn.configure(text="🎤  Speak message", fg_color=SOFT_BTN,
                                 hover_color=SOFT_HOVER, text_color=INK)
        audio = self.recorder.stop() if self.recorder else None
        self.set_status("Understanding what you said... (the first time takes a minute)")
        self.speak_btn.configure(state="disabled")
        lang = LANG_CODES.get(self.settings["language"], "en")

        def work():
            try:
                from voice.speech import transcribe
                text = transcribe(audio, language=lang)
                err = None
            except Exception as e:
                text, err = "", str(e)
            self.after(0, lambda: self._got_speech(text, err))

        threading.Thread(target=work, daemon=True).start()

    def _got_speech(self, text, err):
        self.speak_btn.configure(state="normal")
        if err:
            self.set_status(f"Could not understand the recording: {err}")
            return
        if not text:
            self.set_status("I didn't hear anything. Please press Speak and try again, a little louder.")
            return
        self.textbox.delete("1.0", "end")
        self.textbox.insert("1.0", text)
        self.set_status("Got it. Checking now...")
        self.check()

    # -------------------------------------------------------------- actions
    def paste(self):
        try:
            text = self.clipboard_get()
        except Exception:
            text = ""
        if not text.strip():
            self.set_status("Nothing to paste. First copy the message (press and hold it, then Copy).")
            return
        self.textbox.delete("1.0", "end")
        self.textbox.insert("1.0", text.strip())
        self.set_status("Message pasted. Now press 'Check this message'.")

    def clear(self):
        self.textbox.delete("1.0", "end")
        for w in self.result_holder.winfo_children():
            w.destroy()
        self.set_status("")
        if self.speaker:
            self.speaker.stop()

    def check(self):
        text = self.textbox.get("1.0", "end").strip()
        if len(text) < 4:
            self.set_status("Please paste or speak a message first.")
            self.speak("Please paste or speak a message first.")
            return
        result = analyse(text, self.settings)
        result = self._apply_personal_marks(text, result)
        self.last_text, self.last_result = text, result
        self.show_result(result)
        self._add_history(text, result)
        self.set_status("")
        if self.settings["auto_speak"]:
            self.speak(result["reply"])

    def _apply_personal_marks(self, text, result):
        """If the user already corrected this exact message, respect it -
        but never call a message with a strong red flag 'safe'."""
        mark = self.feedback.get(text.strip().lower())
        if mark == "scam" and result["verdict"] != "SCAM":
            result["verdict"] = "SCAM"
            result["short"] = "You marked this message as a scam before."
            result["reasons"] = ["You told ScamShield this was a scam."] + result["reasons"]
            result["reply"] = "You marked this message as a scam before. Do not reply or click anything."
        elif mark == "safe" and result["verdict"] == "SUSPICIOUS":
            result["verdict"] = "SAFE"
            result["short"] = "You marked this message as safe before."
            result["reply"] = "You marked this message as safe before. Still, never share your OTP or PIN."
        return result

    # -------------------------------------------------------------- result card
    def show_result(self, r):
        for w in self.result_holder.winfo_children():
            w.destroy()
        st = VERDICT_STYLE[r["verdict"]]

        card = ctk.CTkFrame(self.result_holder, fg_color=st["bg"], corner_radius=20,
                            border_width=3, border_color=st["border"])
        card.pack(fill="x")

        top = ctk.CTkFrame(card, fg_color="transparent")
        top.pack(fill="x", padx=26, pady=(22, 6))
        ctk.CTkLabel(top, text=st["icon"], font=ctk.CTkFont(size=56), text_color=st["fg"]
                     ).pack(side="left", padx=(0, 16))
        tbox = ctk.CTkFrame(top, fg_color="transparent")
        tbox.pack(side="left", fill="x", expand=True)
        ctk.CTkLabel(tbox, text=st["title"], font=self.f_big, text_color=st["fg"]).pack(anchor="w")
        ctk.CTkLabel(tbox, text=r["short"], font=self.f_head, text_color=INK, wraplength=720,
                     justify="left").pack(anchor="w")

        # risk meter
        meter = ctk.CTkProgressBar(card, height=14, corner_radius=7, progress_color=st["fg"],
                                   fg_color=("#FFFFFF", "#2A2A2A"))
        meter.pack(fill="x", padx=26, pady=(8, 2))
        meter.set(max(0.04, r["score"] / 100))
        ctk.CTkLabel(card, text=f"Risk: {r['score']} out of 100", font=self.f_small,
                     text_color=MUTED).pack(anchor="w", padx=26)

        # why
        if r["reasons"]:
            ctk.CTkLabel(card, text="Why I think so:", font=self.f_bold, text_color=INK
                         ).pack(anchor="w", padx=26, pady=(14, 4))
            for reason in r["reasons"][:4]:
                ctk.CTkLabel(card, text=f"•  {reason}", font=self.f_body, text_color=INK,
                             wraplength=840, justify="left").pack(anchor="w", padx=36, pady=2)

        # what to do
        ctk.CTkLabel(card, text="What to do:", font=self.f_bold, text_color=INK
                     ).pack(anchor="w", padx=26, pady=(14, 4))
        for step in self._steps(r):
            ctk.CTkLabel(card, text=f"→  {step}", font=self.f_body, text_color=INK,
                         wraplength=840, justify="left").pack(anchor="w", padx=36, pady=2)

        # actions
        actions = ctk.CTkFrame(card, fg_color="transparent")
        actions.pack(fill="x", padx=26, pady=(18, 10))
        actions.grid_columnconfigure((0, 1, 2), weight=1, uniform="a")
        self._action_btn(actions, "🔊  Read aloud", lambda: self.speak(r["reply"])).grid(
            row=0, column=0, sticky="ew", padx=(0, 6))
        fam = self.settings["family_name"] or "family"
        self._action_btn(actions, f"💬  Ask {fam}", self.ask_family).grid(
            row=0, column=1, sticky="ew", padx=6)
        self._action_btn(actions, "🚨  Report / 1930", self.report).grid(
            row=0, column=2, sticky="ew", padx=(6, 0))

        # feedback (personal learning)
        fb = ctk.CTkFrame(card, fg_color="transparent")
        fb.pack(fill="x", padx=26, pady=(4, 20))
        ctk.CTkLabel(fb, text="Was my answer wrong?", font=self.f_small, text_color=MUTED
                     ).pack(side="left")
        ctk.CTkButton(fb, text="It was a scam", font=self.f_small, height=40, width=150,
                      fg_color=("#FFFFFF", "#2A2A2A"), hover_color=SOFT_HOVER, text_color=INK,
                      border_width=1, border_color=LINE, corner_radius=10,
                      command=lambda: self.mark("scam")).pack(side="left", padx=(12, 6))
        ctk.CTkButton(fb, text="It was safe", font=self.f_small, height=40, width=150,
                      fg_color=("#FFFFFF", "#2A2A2A"), hover_color=SOFT_HOVER, text_color=INK,
                      border_width=1, border_color=LINE, corner_radius=10,
                      command=lambda: self.mark("safe")).pack(side="left", padx=6)

        self.after(100, lambda: self.scroll._parent_canvas.yview_moveto(1.0))

    def _action_btn(self, parent, text, cmd):
        return ctk.CTkButton(parent, text=text, font=self.f_btn, height=60, corner_radius=14,
                             fg_color=CARD, hover_color=SOFT_HOVER, text_color=INK,
                             border_width=2, border_color=LINE, command=cmd)

    def _steps(self, r):
        fam = self.settings["family_name"]
        if r["verdict"] == "SCAM":
            steps = ["Do not reply, and do not call any number in the message."]
            if r.get("urls"):
                steps.append("Do not click the link.")
            steps += ["Never share your OTP, PIN, CVV or card number with anyone.",
                      "Delete the message, and block the sender."]
            if fam:
                steps.append(f"Tell {fam} about it.")
            steps.append("If you already paid or shared details: call 1930 right now.")
        elif r["verdict"] == "SUSPICIOUS":
            steps = ["Don't act on it yet. There's no hurry.",
                     f"Ask {fam} or your bank before doing anything." if fam
                     else "Ask a family member or your bank before doing anything.",
                     "If it's from a company, call the number on their official website or card, "
                     "not the one in the message."]
        else:
            steps = ["You can read it normally.",
                     "If it later asks for money, an OTP or a PIN, check again."]
        return steps

    def ask_family(self):
        phone = "".join(ch for ch in self.settings["family_phone"] if ch.isdigit())
        if not phone:
            SettingsWindow(self, note="Add a family member's WhatsApp number so you can ask them with one tap.")
            return
        if len(phone) == 10:
            phone = "91" + phone
        verdict = VERDICT_STYLE[self.last_result["verdict"]]["title"] if self.last_result else ""
        msg = (f"Hi {self.settings['family_name']}, I got this message. ScamShield says: {verdict}. "
               f"Can you check it for me?\n\n\"{self.last_text}\"")
        webbrowser.open(f"https://wa.me/{phone}?text={quote(msg)}")

    def report(self):
        win = ctk.CTkToplevel(self)
        win.title("Report a scam")
        win.geometry("620x420")
        win.configure(fg_color=BG)
        win.transient(self)
        ctk.CTkLabel(win, text="Lost money or shared your OTP?", font=self.f_head,
                     text_color=INK).pack(pady=(30, 6))
        ctk.CTkLabel(win, text="Call this free number right away:", font=self.f_body,
                     text_color=MUTED).pack()
        ctk.CTkLabel(win, text="1930", font=ctk.CTkFont(size=72, weight="bold"),
                     text_color=("#B71C1C", "#FF6B6B")).pack(pady=6)
        ctk.CTkLabel(win, text="Then call your bank to block your card or account.",
                     font=self.f_body, text_color=INK).pack(pady=(0, 14))
        ctk.CTkButton(win, text="Open cybercrime.gov.in", font=self.f_btn, height=58,
                      fg_color=PRIMARY, hover_color=PRIMARY_HOVER, corner_radius=14,
                      command=lambda: webbrowser.open("https://cybercrime.gov.in")).pack(pady=4)
        ctk.CTkButton(win, text="Close", font=self.f_body, height=48, fg_color=SOFT_BTN,
                      hover_color=SOFT_HOVER, text_color=INK, corner_radius=14,
                      command=win.destroy).pack(pady=8)

    # -------------------------------------------------------------- personal learning
    def mark(self, label):
        if not self.last_text:
            return
        new = not FEEDBACK_FILE.exists()
        with open(FEEDBACK_FILE, "a", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            if new:
                w.writerow(["label", "text"])
            w.writerow([label, self.last_text])
        self.feedback[self.last_text.strip().lower()] = label
        self.set_status("Thank you! ScamShield is learning from your answer...")
        self._retrain(done_msg="Thank you! ScamShield learned from your answer.")

    def _retrain(self, done_msg="ScamShield is ready."):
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
            self.set_status("Getting ScamShield ready for first use (about a minute)... "
                            "You can already check messages.")
            self._retrain(done_msg="ScamShield is fully ready.")

    # -------------------------------------------------------------- history
    def _add_history(self, text, r):
        self.history.insert(0, {"time": datetime.now().strftime("%d %b %Y, %I:%M %p"),
                                "verdict": r["verdict"], "text": text})
        self.history = self.history[:50]
        save_json(HISTORY_FILE, self.history)

    # -------------------------------------------------------------- settings changed
    def apply_settings(self):
        save_json(SETTINGS_FILE, self.settings)
        ctk.set_appearance_mode(self.settings["theme"])
        self.logo.configure(bg=self._c(BG))
        draw_shield(self.logo, 58, self._c(PRIMARY))
        base = TEXT_SIZES.get(self.settings["text_size"], 18)
        for font, delta in [(self.f_body, 0), (self.f_bold, 0), (self.f_small, -3), (self.f_title, 12),
                            (self.f_head, 4), (self.f_btn, 2), (self.f_big, 18), (self.f_input, 1)]:
            font.configure(size=base + delta)
        self._update_greeting()
        if self.last_result:
            self.show_result(analyse(self.last_text, self.settings))


# ================================================================== SETTINGS
class SettingsWindow(ctk.CTkToplevel):
    def __init__(self, app, first_run=False, note=None):
        super().__init__(app)
        self.app = app
        s = app.settings
        self.title("ScamShield - Settings" if not first_run else "Welcome to ScamShield")
        self.geometry("720x820")
        self.configure(fg_color=BG)
        self.transient(app)
        self.after(150, self.grab_set)

        body = ctk.CTkScrollableFrame(self, fg_color=BG)
        body.pack(fill="both", expand=True, padx=8, pady=8)
        F = app

        if first_run:
            ctk.CTkLabel(body, text="Welcome!", font=F.f_title, text_color=INK).pack(anchor="w", padx=20, pady=(16, 0))
            ctk.CTkLabel(body, text="Let's set up ScamShield for you. You can change this any time.",
                         font=F.f_body, text_color=MUTED, wraplength=620, justify="left").pack(anchor="w", padx=20, pady=(0, 10))
        if note:
            ctk.CTkLabel(body, text=note, font=F.f_bold, text_color=PRIMARY, wraplength=620,
                         justify="left").pack(anchor="w", padx=20, pady=(10, 6))

        self.name = self._entry(body, "What should I call you?", s["user_name"], "e.g. Paati, Thatha, Uncle, Lakshmi")
        self.fam = self._entry(body, "Who should you ask when unsure? (family member's name)",
                               s["family_name"], "e.g. Yashwanth")
        self.phone = self._entry(body, "Their WhatsApp number", s["family_phone"], "10-digit mobile number")

        self._label(body, "Which language will you speak in?")
        self.lang = ctk.CTkSegmentedButton(body, values=["English", "Tamil", "Hindi"], font=F.f_bold, height=48, **SEG_STYLE)
        self.lang.set(s["language"])
        self.lang.pack(fill="x", padx=20, pady=(0, 6))
        ctk.CTkLabel(body, text="Tamil and Hindi speech is translated to English before checking.",
                     font=F.f_small, text_color=MUTED).pack(anchor="w", padx=20)

        self._label(body, "Text size")
        self.size = ctk.CTkSegmentedButton(body, values=list(TEXT_SIZES), font=F.f_bold, height=48, **SEG_STYLE)
        self.size.set(s["text_size"])
        self.size.pack(fill="x", padx=20)

        self._label(body, "Screen colour")
        self.theme = ctk.CTkSegmentedButton(body, values=["Light", "Dark"], font=F.f_bold, height=48, **SEG_STYLE)
        self.theme.set(s["theme"])
        self.theme.pack(fill="x", padx=20)

        self._label(body, "Speaking speed")
        speed_row = ctk.CTkFrame(body, fg_color="transparent")
        speed_row.pack(fill="x", padx=20)
        ctk.CTkLabel(speed_row, text="Slow", font=F.f_small, text_color=MUTED).pack(side="left")
        self.rate = ctk.CTkSlider(speed_row, from_=100, to=200, number_of_steps=10, height=22)
        self.rate.set(s["speech_rate"])
        self.rate.pack(side="left", fill="x", expand=True, padx=10)
        ctk.CTkLabel(speed_row, text="Fast", font=F.f_small, text_color=MUTED).pack(side="left")

        self.auto = ctk.CTkSwitch(body, text="Read the answer aloud automatically", font=F.f_body)
        if s["auto_speak"]:
            self.auto.select()
        self.auto.pack(anchor="w", padx=20, pady=(18, 4))

        self._label(body, "Trusted names or words (one per line)")
        ctk.CTkLabel(body, text="e.g. your grandchildren's names, your bank's sender name. "
                                "This lowers the risk a little, but never hides a real red flag.",
                     font=F.f_small, text_color=MUTED, wraplength=620, justify="left").pack(anchor="w", padx=20)
        self.trusted = ctk.CTkTextbox(body, height=100, font=F.f_body, fg_color=CARD, text_color=INK,
                                      border_width=1, border_color=LINE)
        self.trusted.insert("1.0", "\n".join(s["trusted_words"]))
        self.trusted.pack(fill="x", padx=20, pady=(6, 10))

        btns = ctk.CTkFrame(self, fg_color="transparent")
        btns.pack(fill="x", padx=20, pady=(0, 18))
        ctk.CTkButton(btns, text="Save", font=F.f_btn, height=60, corner_radius=14,
                      fg_color=PRIMARY, hover_color=PRIMARY_HOVER, command=self.save
                      ).pack(side="right")
        ctk.CTkButton(btns, text="Cancel", font=F.f_body, height=60, corner_radius=14,
                      fg_color=SOFT_BTN, hover_color=SOFT_HOVER, text_color=INK, command=self.destroy
                      ).pack(side="right", padx=10)

    def _label(self, parent, text):
        ctk.CTkLabel(parent, text=text, font=self.app.f_bold, text_color=INK, wraplength=640,
                     justify="left").pack(anchor="w", padx=20, pady=(16, 6))

    def _entry(self, parent, label, value, hint):
        self._label(parent, label)
        e = ctk.CTkEntry(parent, font=self.app.f_body, height=50, corner_radius=12,
                         placeholder_text=hint, fg_color=CARD, text_color=INK, border_color=LINE)
        if value:
            e.insert(0, value)
        e.pack(fill="x", padx=20)
        return e

    def save(self):
        s = self.app.settings
        s["user_name"] = self.name.get().strip()
        s["family_name"] = self.fam.get().strip()
        s["family_phone"] = self.phone.get().strip()
        s["language"] = self.lang.get()
        s["text_size"] = self.size.get()
        s["theme"] = self.theme.get()
        s["speech_rate"] = int(self.rate.get())
        s["auto_speak"] = bool(self.auto.get())
        s["trusted_words"] = [w.strip() for w in self.trusted.get("1.0", "end").splitlines() if w.strip()]
        s["first_run_done"] = True
        self.app.apply_settings()
        self.destroy()


# ================================================================== HISTORY
class HistoryWindow(ctk.CTkToplevel):
    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.title("ScamShield - Messages you checked")
        self.geometry("820x700")
        self.configure(fg_color=BG)
        self.transient(app)
        F = app

        ctk.CTkLabel(self, text="Messages you checked", font=F.f_title, text_color=INK
                     ).pack(anchor="w", padx=24, pady=(20, 8))
        body = ctk.CTkScrollableFrame(self, fg_color=BG)
        body.pack(fill="both", expand=True, padx=12, pady=(0, 12))

        if not app.history:
            ctk.CTkLabel(body, text="Nothing here yet.", font=F.f_body, text_color=MUTED).pack(pady=40)
        for item in app.history:
            st = VERDICT_STYLE[item["verdict"]]
            row = ctk.CTkFrame(body, fg_color=st["bg"], corner_radius=14, border_width=2,
                               border_color=st["border"])
            row.pack(fill="x", padx=8, pady=6)
            ctk.CTkLabel(row, text=f"{st['icon']}  {st['title']}", font=F.f_bold, text_color=st["fg"]
                         ).pack(anchor="w", padx=16, pady=(10, 0))
            preview = item["text"] if len(item["text"]) < 140 else item["text"][:140] + "..."
            ctk.CTkLabel(row, text=preview, font=F.f_body, text_color=INK, wraplength=700,
                         justify="left").pack(anchor="w", padx=16)
            bottom = ctk.CTkFrame(row, fg_color="transparent")
            bottom.pack(fill="x", padx=16, pady=(2, 10))
            ctk.CTkLabel(bottom, text=item["time"], font=F.f_small, text_color=MUTED).pack(side="left")
            ctk.CTkButton(bottom, text="Check again", font=F.f_small, height=36, width=130,
                          fg_color=CARD, hover_color=SOFT_HOVER, text_color=INK, corner_radius=10,
                          command=lambda t=item["text"]: self.reopen(t)).pack(side="right")

    def reopen(self, text):
        self.app.textbox.delete("1.0", "end")
        self.app.textbox.insert("1.0", text)
        self.destroy()
        self.app.check()


if __name__ == "__main__":
    app = ScamShieldApp()
    app.mainloop()
