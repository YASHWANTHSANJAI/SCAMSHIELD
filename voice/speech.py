"""
speech.py - Listening and speaking in 10 Indian languages.

Listening (offline, faster-whisper):
    rec = Recorder(); rec.start(); ... audio = rec.stop()
    native, english = transcribe(audio, language="ta", accuracy="fast")
  `native`  = what the person said, in their own script (shown on screen)
  `english` = an English translation, so the full scam rules can check it too

Speaking:
    speaker = Speaker()
    speaker.say("...", lang="ta", gender="female", speed="slow", fallback_en="...")
  Uses natural Microsoft neural voices through edge-tts (needs internet).
  Every spoken sentence is cached, so repeating it works offline.
  Without internet it falls back to the offline Windows voice in English.
"""

import hashlib
import queue
import threading
import time
from pathlib import Path

import numpy as np

SAMPLE_RATE = 16000
MAX_SECONDS = 60
CACHE_DIR = Path(__file__).resolve().parent.parent / "user_data" / "voice_cache"

# Neural voices: (female, male) for each language
VOICES = {
    "en": ("en-IN-NeerjaNeural", "en-IN-PrabhatNeural"),
    "ta": ("ta-IN-PallaviNeural", "ta-IN-ValluvarNeural"),
    "hi": ("hi-IN-SwaraNeural", "hi-IN-MadhurNeural"),
    "te": ("te-IN-ShrutiNeural", "te-IN-MohanNeural"),
    "ml": ("ml-IN-SobhanaNeural", "ml-IN-MidhunNeural"),
    "kn": ("kn-IN-SapnaNeural", "kn-IN-GaganNeural"),
    "bn": ("bn-IN-TanishaaNeural", "bn-IN-BashkarNeural"),
    "mr": ("mr-IN-AarohiNeural", "mr-IN-ManoharNeural"),
    "gu": ("gu-IN-DhwaniNeural", "gu-IN-NiranjanNeural"),
    "pa": ("pa-IN-VaaniNeural", "pa-IN-OjasNeural"),
}
RATES = {"slow": "-25%", "normal": "-8%", "fast": "+12%"}
OFFLINE_RATES = {"slow": 125, "normal": 150, "fast": 180}
MODEL_SIZES = {"fast": "small", "best": "medium"}

_whisper = {}
_whisper_lock = threading.Lock()


# ================================================================ listening
class Recorder:
    """Records from the default microphone until stop() is called."""

    def __init__(self):
        self._frames = []
        self._stream = None
        self.level = 0.0  # live loudness 0..1, used for the pulsing mic

    def start(self):
        import sounddevice as sd
        self._frames = []

        def callback(indata, frames, time_info, status):
            self._frames.append(indata.copy())
            self.level = float(min(1.0, np.abs(indata).mean() * 25))
            if len(self._frames) * frames > SAMPLE_RATE * MAX_SECONDS:
                raise sd.CallbackStop()

        self._stream = sd.InputStream(samplerate=SAMPLE_RATE, channels=1,
                                      dtype="float32", callback=callback)
        self._stream.start()

    def stop(self):
        if self._stream is not None:
            try:
                self._stream.stop()
                self._stream.close()
            finally:
                self._stream = None
        self.level = 0.0
        if not self._frames:
            return np.zeros(0, dtype="float32")
        return np.concatenate(self._frames)[:, 0]


def load_whisper(accuracy="fast"):
    """Loads Whisper once per size: GPU if available, otherwise CPU."""
    size = MODEL_SIZES.get(accuracy, "small")
    with _whisper_lock:
        if size not in _whisper:
            from faster_whisper import WhisperModel
            try:
                _whisper[size] = WhisperModel(size, device="cuda", compute_type="float16")
            except Exception:
                _whisper[size] = WhisperModel(size, device="cpu", compute_type="int8")
    return _whisper[size]


def _run(model, audio, language, task):
    segments, _ = model.transcribe(audio, language=language, task=task,
                                   vad_filter=True, beam_size=5)
    return " ".join(seg.text.strip() for seg in segments).strip()


def transcribe(audio, language="en", accuracy="fast"):
    """Return (text in the speaker's language, English translation)."""
    if audio is None or len(audio) < SAMPLE_RATE * 0.5:
        return "", ""
    model = load_whisper(accuracy)
    native = _run(model, audio, language, "transcribe")
    if language == "en" or not native:
        return native, native
    english = _run(model, audio, language, "translate")
    return native, english


# ================================================================ speaking
def _cache_path(voice, rate, text):
    key = hashlib.sha1(f"{voice}|{rate}|{text}".encode("utf-8")).hexdigest()[:24]
    return CACHE_DIR / f"{key}.mp3"


def _make_neural(text, voice, rate):
    """Create (or reuse) an mp3 with a neural voice. Raises when offline."""
    path = _cache_path(voice, rate, text)
    if path.exists() and path.stat().st_size > 0:
        return path
    import asyncio
    import edge_tts
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".part")

    async def go():
        await edge_tts.Communicate(text, voice, rate=rate).save(str(tmp))

    asyncio.run(asyncio.wait_for(go(), timeout=20))
    if not tmp.exists() or tmp.stat().st_size == 0:
        raise RuntimeError("no audio received")
    tmp.replace(path)
    return path


class Speaker:
    """Speaks in a background thread so the window never freezes."""

    def __init__(self):
        self._queue = queue.Queue()
        self._stop = threading.Event()
        self._busy = False
        self._mixer_ready = False
        threading.Thread(target=self._worker, daemon=True).start()

    @property
    def speaking(self):
        return self._busy

    def say(self, text, lang="en", gender="female", speed="slow", fallback_en=None, on_offline=None):
        """Speak `text` in `lang`. If the neural voice can't be reached, speak
        `fallback_en` with the offline English voice (and call on_offline)."""
        if not text:
            return
        self.stop()
        self._queue.put((text, lang, gender, speed, fallback_en, on_offline))

    def stop(self):
        while True:
            try:
                self._queue.get_nowait()
            except queue.Empty:
                break
        self._stop.set()
        if self._mixer_ready:
            try:
                import pygame
                pygame.mixer.music.stop()
            except Exception:
                pass

    # ---------------------------------------------------------- internals
    def _worker(self):
        while True:
            job = self._queue.get()
            self._stop.clear()
            self._busy = True
            try:
                self._speak(*job)
            except Exception as e:
                print(f"(Voice error: {e})")
            finally:
                self._busy = False

    def _speak(self, text, lang, gender, speed, fallback_en, on_offline):
        female, male = VOICES.get(lang, VOICES["en"])
        order = [female, male] if gender == "female" else [male, female]
        rate = RATES.get(speed, RATES["slow"])
        for voice in order:
            if self._stop.is_set():
                return
            try:
                path = _make_neural(text, voice, rate)
            except Exception:
                continue
            try:
                self._play(path)
                return
            except Exception as e:
                print(f"(Audio playback problem: {e})")
                break
        if self._stop.is_set():
            return
        # Offline: Windows' built-in voice speaks English only
        if lang != "en":
            if on_offline:
                on_offline()
            text = fallback_en
        if text:
            self._speak_offline(text, speed)

    def _play(self, path):
        import pygame
        if not self._mixer_ready:
            pygame.mixer.init()
            self._mixer_ready = True
        pygame.mixer.music.load(str(path))
        pygame.mixer.music.play()
        while pygame.mixer.music.get_busy():
            if self._stop.is_set():
                pygame.mixer.music.stop()
                break
            time.sleep(0.05)
        try:
            pygame.mixer.music.unload()
        except Exception:
            pass

    def _speak_offline(self, text, speed):
        import pyttsx3
        engine = pyttsx3.init()          # fresh engine each time is most reliable on Windows
        engine.setProperty("rate", OFFLINE_RATES.get(speed, 125))
        engine.say(text)
        engine.runAndWait()
        engine.stop()


def play_alarm():
    """A short warning tone for scams (Windows; silent elsewhere)."""
    def beep():
        try:
            import winsound
            for f in (988, 740, 988, 740):
                winsound.Beep(f, 170)
        except Exception:
            pass
    threading.Thread(target=beep, daemon=True).start()
