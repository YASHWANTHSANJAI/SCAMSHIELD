"""
cli.py - ScamShield in the Command Prompt (for testing)

Run:
    python cli.py            -> paste a message, get a verdict
    python cli.py --speak    -> same, and the answer is read aloud
    python cli.py --demo     -> runs built-in sample messages
"""

import sys

from engine import analyse

COLORS = {"SCAM": "\033[91m", "SUSPICIOUS": "\033[93m", "SAFE": "\033[92m"}
RESET = "\033[0m"
ICONS = {"SCAM": "[X] SCAM", "SUSPICIOUS": "[!] BE CAREFUL", "SAFE": "[OK] LOOKS SAFE"}

DEMO_MESSAGES = [
    "Dear customer your SBI KYC is expired. Update now at sbi-kyc-update.xyz or your account will be blocked within 24 hours.",
    "Your electricity will be disconnected tonight at 9.30pm as last month bill not updated. Call officer 9876543210 immediately.",
    "Congratulations! You won Rs 25 lakh in KBC lucky draw. Pay Rs 5000 registration fee to kbc.prize@ybl",
    "Your OTP for login is 482910. Do not share this with anyone. - SBI",
    "Hi Paati, I will reach home by 7 pm. Keep dinner ready.",
    "Your parcel is held by customs, it contains drugs. Contact cyber cell or face arrest.",
]

_tts = None


def speak(text):
    global _tts
    try:
        import pyttsx3
        if _tts is None:
            _tts = pyttsx3.init()
            _tts.setProperty("rate", 150)  # slower, clearer for elderly users
        _tts.say(text)
        _tts.runAndWait()
    except Exception as e:
        print(f"(Voice not available: {e})")


def show(text, use_voice=False, debug=True):
    result = analyse(text)
    v = result["verdict"]
    if v == "EMPTY":
        print(result["reply"])
        return

    print()
    print(f"{COLORS[v]}{'=' * 60}")
    print(f"  {ICONS[v]}   (risk score: {result['score']}/100)")
    print(f"{'=' * 60}{RESET}")
    print(result["reply"])

    if debug:
        prob = result["ml_probability"]
        print(f"\n  [debug] rules: {result['matched_rules'] or 'none'} (+{result['rule_points']})")
        print(f"  [debug] links: {result['urls'] or 'none'} ({result['url_points']:+d})")
        print(f"  [debug] AI model scam chance: {'not trained' if prob is None else f'{prob:.0%}'}")
    print()

    if use_voice:
        speak(result["reply"])


def main():
    use_voice = "--speak" in sys.argv

    if "--demo" in sys.argv:
        for msg in DEMO_MESSAGES:
            print(f"\nMESSAGE: {msg}")
            show(msg, use_voice)
        return

    print("=" * 60)
    print("  ScamShield v1 - Is this message a scam?")
    print("  Paste a message and press Enter. Type 'q' to quit.")
    print("=" * 60)

    while True:
        try:
            text = input("\nMessage> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if text.lower() in {"q", "quit", "exit"}:
            break
        show(text, use_voice)

    print("Stay safe!")


if __name__ == "__main__":
    if sys.platform == "win32":
        import os
        os.system("")  # enables colors in Windows Command Prompt
    main()
