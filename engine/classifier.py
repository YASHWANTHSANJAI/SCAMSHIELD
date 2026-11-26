"""
classifier.py - Loads the trained text model and returns a scam probability.

If the model has not been trained yet, it returns None and ScamShield
still works using the rules and link checks.
"""

from pathlib import Path

import joblib

MODEL_PATH = Path(__file__).resolve().parent.parent / "model" / "scam_model.joblib"

_model = None


def _load():
    global _model
    if _model is None and MODEL_PATH.exists():
        _model = joblib.load(MODEL_PATH)
    return _model


def reload():
    """Load the model again (after retraining from the app)."""
    global _model
    _model = None
    return _load()


def scam_probability(text: str):
    """Return a number from 0.0 (safe) to 1.0 (scam), or None if no model."""
    model = _load()
    if model is None:
        return None
    return float(model.predict_proba([text])[0][1])
