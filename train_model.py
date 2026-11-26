"""
train_model.py - Trains the ScamShield text classifier.

Uses:
  1. data/india_messages.csv   (included - Indian scam and safe examples)
  2. data/SMSSpamCollection    (included - UCI SMS Spam Collection, 5,574 messages, CC BY 4.0)
  3. user_data/feedback.csv    (your own corrections from the app, counted 10x)

Run once:   python train_model.py
Output:     model/scam_model.joblib
The app also calls train() by itself on first use and after each correction.
"""

from pathlib import Path

import joblib
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report
from sklearn.model_selection import train_test_split
from sklearn.pipeline import FeatureUnion, Pipeline

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
MODEL_DIR = ROOT / "model"
FEEDBACK = ROOT / "user_data" / "feedback.csv"


def load_data(verbose=True):
    frames = []

    india = pd.read_csv(DATA / "india_messages.csv")
    india["label"] = (india["label"] == "scam").astype(int)
    frames.append(pd.concat([india] * 5, ignore_index=True))  # count Indian examples 5x
    if verbose:
        print(f"Loaded {len(india)} Indian examples")

    if FEEDBACK.exists():
        fb = pd.read_csv(FEEDBACK)
        if len(fb):
            fb["label"] = (fb["label"] == "scam").astype(int)
            frames.append(pd.concat([fb[["label", "text"]]] * 10, ignore_index=True))
            if verbose:
                print(f"Loaded {len(fb)} of your own corrections")

    uci_path = DATA / "SMSSpamCollection"
    if uci_path.exists():
        uci = pd.read_csv(uci_path, sep="\t", header=None, names=["label", "text"],
                          quoting=3, encoding="latin-1")
        uci["label"] = (uci["label"] == "spam").astype(int)
        frames.append(uci)
        if verbose:
            print(f"Loaded {len(uci)} UCI SMS Spam Collection messages")
    elif verbose:
        print("UCI dataset not found in data/ - training on Indian examples only.")

    return pd.concat(frames, ignore_index=True).dropna()


def build_model():
    return Pipeline([
        ("features", FeatureUnion([
            ("words", TfidfVectorizer(lowercase=True, ngram_range=(1, 2), sublinear_tf=True)),
            ("chars", TfidfVectorizer(lowercase=True, analyzer="char_wb", ngram_range=(3, 5),
                                      min_df=2, sublinear_tf=True)),
        ])),
        ("clf", LogisticRegression(max_iter=2000, class_weight="balanced", C=5)),
    ])


def train(verbose=True, report=False):
    df = load_data(verbose)
    MODEL_DIR.mkdir(exist_ok=True)

    if report:
        X_tr, X_te, y_tr, y_te = train_test_split(df["text"], df["label"], test_size=0.2,
                                                  random_state=42, stratify=df["label"])
        m = build_model().fit(X_tr, y_tr)
        print("\nAI model test results:")
        print(classification_report(y_te, m.predict(X_te), target_names=["safe", "scam"]))

    model = build_model().fit(df["text"], df["label"])
    joblib.dump(model, MODEL_DIR / "scam_model.joblib")
    if verbose:
        print(f"Model saved to {MODEL_DIR / 'scam_model.joblib'}")
    return model


if __name__ == "__main__":
    train(verbose=True, report=True)
