"""
speech.py - Microphone input (faster-whisper) and spoken replies (pyttsx3).

Listening:
    rec = Recorder(); rec.start(); ... rec.stop() -> numpy audio
    text = transcribe(audio, language="en")     # "en", "ta" (Tamil), "hi" (Hindi)
  For Tamil or Hindi, Whisper TRANSLATES the speech to English, so the
  scam rules can understand it.

Speaking:
    speaker = Speaker(rate=145); speaker.say("..."); speaker.stop()

You can swap these for your Optimus stt/tts code later; the app only
uses Recorder, transcribe() and Speaker.
"""

import queue
import threading

import numpy as np

SAMPLE_RATE = 16000
MAX_SECONDS = 60

_whisper_model = None
_whisper_lock = threading.Lock()


# ---------------------------------------------------------------- listening
class Recorder:
    """Records from the default microphone until stop() is called."""

    def __init__(self):
        self._frames = []
        self._stream = None
        self.level = 0.0  # live volume 0..1 for the UI

    def start(self):
        import sounddevice as sd
        self._frames = []

        def callback(indata, frames, time_info, status):
            self._frames.append(indata.copy())
            self.level = float(min(1.0, np.abs(indata).mean() * 20))
            if len(self._frames) * frames > SAMPLE_RATE * MAX_SECONDS:
                raise sd.CallbackStop()

        self._stream = sd.InputStream(samplerate=SAMPLE_RATE, channels=1,
                                      dtype="float32", callback=callback)
        self._stream.start()

    def stop(self):
        if self._stream is not None:
            self._stream.stop()
            self._stream.close()
            self._stream = None
        if not self._frames:
            return np.zeros(0, dtype="float32")
        return np.concatenate(self._frames)[:, 0]


def load_whisper(model_size="small"):
    """Loads Whisper once. Uses the GPU if available, otherwise the CPU."""
    global _whisper_model
    with _whisper_lock:
        if _whisper_model is None:
            from faster_whisper import WhisperModel
            try:
                _whisper_model = WhisperModel(model_size, device="cuda", compute_type="float16")
            except Exception:
                _whisper_model = WhisperModel(model_size, device="cpu", compute_type="int8")
    return _whisper_model


def transcribe(audio, language="en"):
    """Turn recorded audio into English text."""
    if audio is None or len(audio) < SAMPLE_RATE * 0.5:
        return ""
    model = load_whisper()
    task = "transcribe" if language == "en" else "translate"
    segments, _ = model.transcribe(audio, language=language, task=task,
                                   vad_filter=True, beam_size=5)
    return " ".join(seg.text.strip() for seg in segments).strip()


# ---------------------------------------------------------------- speaking
class Speaker:
    """Speaks text in a background thread so the window never freezes."""

    def __init__(self, rate=145):
        self.rate = rate
        self._queue = queue.Queue()
        self._engine = None
        self._busy = False
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        try:
            import pyttsx3
            self._engine = pyttsx3.init()
        except Exception as e:
            print(f"(Voice not available: {e})")
            return
        while True:
            text = self._queue.get()
            if text is None:
                break
            try:
                self._busy = True
                self._engine.setProperty("rate", self.rate)
                self._engine.say(text)
                self._engine.runAndWait()
            except Exception as e:
                print(f"(Voice error: {e})")
            finally:
                self._busy = False

    @property
    def speaking(self):
        return self._busy

    def say(self, text):
        self.stop()
        self._queue.put(text)

    def stop(self):
        while not self._queue.empty():
            try:
                self._queue.get_nowait()
            except queue.Empty:
                break
        if self._engine is not None and self._busy:
            try:
                self._engine.stop()
            except Exception:
                pass
