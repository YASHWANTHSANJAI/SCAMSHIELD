"""
Accuracy test for ScamShield.

Run:  python -m tests.test_engine

Checks every message in the tests/*.csv files:
  - DANGEROUS MISS : a scam that ScamShield called SAFE  (must be 0)
  - WARNED         : a scam that only got "Be careful"
  - FALSE ALARM    : a normal message that was flagged
"""

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from engine import analyse  # noqa: E402

TEST_FILES = ["eval_messages.csv", "fresh_messages.csv", "blind_messages.csv", "blind2_messages.csv", "indic_messages.csv"]

total_scam = caught = warned = missed = 0
total_safe = ok_safe = 0
problems = []

for name in TEST_FILES:
    path = Path(__file__).parent / name
    if not path.exists():
        continue
    with open(path, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            v = analyse(row["text"])["verdict"]
            if row["label"] == "scam":
                total_scam += 1
                if v == "SCAM":
                    caught += 1
                elif v == "SUSPICIOUS":
                    warned += 1
                    problems.append(("WARNED", row["text"]))
                else:
                    missed += 1
                    problems.append(("DANGEROUS MISS", row["text"]))
            else:
                total_safe += 1
                if v == "SAFE":
                    ok_safe += 1
                else:
                    problems.append((f"FALSE ALARM ({v})", row["text"]))

for kind, text in problems:
    print(f"{kind:<22} {text[:90]}")

print()
print(f"Scam messages : {total_scam}")
print(f"  caught as SCAM      : {caught}")
print(f"  only 'Be careful'   : {warned}")
print(f"  DANGEROUS MISSES    : {missed}")
print(f"Normal messages : {total_safe}")
print(f"  correctly SAFE      : {ok_safe}")
print(f"  false alarms        : {total_safe - ok_safe}")

sys.exit(1 if missed else 0)
