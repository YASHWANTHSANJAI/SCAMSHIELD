"""
i18n.py - Loads the app's text in the user's language.

Each language lives in i18n/<code>.json. Any text missing in a language
falls back to English, so a half-finished translation never breaks the app.
"""

import json
from pathlib import Path

I18N_DIR = Path(__file__).resolve().parent.parent / "i18n"

# code, English name (native names come from each file's "lang_name")
LANGUAGES = [
    ("en", "English"), ("ta", "Tamil"), ("hi", "Hindi"), ("te", "Telugu"),
    ("ml", "Malayalam"), ("kn", "Kannada"), ("bn", "Bengali"), ("mr", "Marathi"),
    ("gu", "Gujarati"), ("pa", "Punjabi"),
]
LANG_CODES = [c for c, _ in LANGUAGES]


def _load(code):
    path = I18N_DIR / f"{code}.json"
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


_EN = _load("en")


def native_name(code):
    return _load(code).get("lang_name", dict(LANGUAGES).get(code, code))


class Translator:
    def __init__(self, code="en"):
        self.set_language(code)

    def set_language(self, code):
        self.code = code if code in LANG_CODES else "en"
        self.strings = {**_EN, **_load(self.code)}

    def t(self, key, **params):
        text = self.strings.get(key, _EN.get(key, key))
        if params:
            try:
                text = text.format(**params)
            except (KeyError, IndexError, ValueError):
                pass
        return text
