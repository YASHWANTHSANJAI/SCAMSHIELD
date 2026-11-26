<div align="center">

<img src="assets/scamshield.png" alt="ScamShield logo" width="96">

# ScamShield

**A voice-enabled scam detector built for elderly users in India.**

Paste or speak a suspicious SMS, WhatsApp message, email or call script, and ScamShield explains, in plain language and out loud, whether it is a scam and exactly what to do next.

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![Platform](https://img.shields.io/badge/Platform-Windows-0078D6?logo=windows&logoColor=white)
![scikit-learn](https://img.shields.io/badge/ML-scikit--learn-F7931E?logo=scikitlearn&logoColor=white)
![Speech](https://img.shields.io/badge/Speech-faster--whisper-6E40C9)
![License](https://img.shields.io/badge/License-MIT-green)

</div>

---

## Table of contents

- [The problem](#the-problem)
- [The solution](#the-solution)
- [Screenshots](#screenshots)
- [Key features](#key-features)
- [How it works](#how-it-works)
- [Accuracy](#accuracy)
- [Installation](#installation)
- [Usage](#usage)
- [Project structure](#project-structure)
- [Tech stack](#tech-stack)
- [Privacy](#privacy)
- [Limitations](#limitations)
- [Roadmap](#roadmap)
- [Credits](#credits)
- [Disclaimer](#disclaimer)

---

## The problem

Phone and SMS fraud is one of the fastest-growing crimes in India. Fake KYC updates, electricity disconnection threats, lottery wins, "digital arrest" calls and *"Mom, this is my new number"* messages target people who are less familiar with technology, and older adults lose the most.

Most existing protection tools assume a tech-savvy user: small text, technical warnings and English-only interfaces. An elderly person who receives a frightening message usually has no quick, trustworthy way to check it, and often no one to ask in the moment.

## The solution

ScamShield gives that person a second opinion in seconds:

1. **Show the message:** paste it, or press **Speak** and read it aloud in English, Tamil or Hindi.
2. **Get a clear verdict:** 🔴 **SCAM**, 🟡 **BE CAREFUL** or 🟢 **LOOKS SAFE**, spoken aloud.
3. **Know what to do:** simple next steps, a one-tap button to ask a family member on WhatsApp, and the national cyber crime helpline **1930**.

> *"Paati, be careful. This looks like a fake KYC update message. Banks never ask for this through an SMS link. Do not click the link. If you are unsure, call Yashwanth."*

---

## Screenshots

| Home | Scam detected |
|:---:|:---:|
| <img src="docs/screenshots/home.png" width="420"> | <img src="docs/screenshots/scam.png" width="420"> |
| **Safe message** | **Personal setup (first launch)** |
| <img src="docs/screenshots/safe.png" width="420"> | <img src="docs/screenshots/setup.png" width="420"> |

---

## Key features

| Feature | Description |
|---|---|
| **Elderly-friendly interface** | One large message box, big buttons, large and extra-large text sizes, high-contrast light and dark themes |
| **Voice input** | Speak the message in English, Tamil or Hindi; speech is transcribed offline with faster-whisper |
| **Voice output** | The verdict, reasons and advice are read aloud at a slow, clear pace |
| **Explainable verdicts** | Every result shows *"Why I think so"* and *"What to do"* in plain language, never just a score |
| **Personalisation** | Greets the user by name and suggests the family member they trust when unsure |
| **Ask family** | Sends the suspicious message and the verdict to a family member on WhatsApp in one tap |
| **Learns from corrections** | "It was a scam" / "It was safe" feedback retrains the model on that user's own examples |
| **Report / 1930** | Opens the national cyber crime portal and shows the helpline number |
| **History** | Keeps a list of previously checked messages |
| **Cautious by design** | Built so that a scam is never quietly marked safe (see below) |

---

## How it works

ScamShield combines three independent detectors and a cautious scoring layer:

```
            ┌──────────────┐
 Message ──▶│  Rule engine │──┐
 (typed or  └──────────────┘  │
  spoken)   ┌──────────────┐  │    ┌──────────────┐    ┌──────────────────────┐
         ──▶│ Link checker │──┼──▶ │    Scorer    │──▶ │ Verdict + reasons +  │
            └──────────────┘  │    │  (cautious)  │    │ spoken, personal tip │
            ┌──────────────┐  │    └──────────────┘    └──────────────────────┘
         ──▶│ AI classifier│──┘
            └──────────────┘
```

**1. Rule engine** (`engine/rules.py`)
More than 20 groups of red-flag patterns written from real Indian scam formats: requests for OTP, PIN, CVV or card numbers; "scan this QR / enter your PIN to receive money"; remote-access apps (AnyDesk, TeamViewer, APK files); digital-arrest and police threats; fees to release prizes, loans or parcels; fake jobs and investment schemes; family-emergency impersonation; KYC, PAN and Aadhaar updates; electricity and gas disconnection threats; and more. Patterns cover English, Hinglish and Tanglish. Safety advice such as *"Never share your OTP"* is recognised and not treated as a red flag.

**2. Link checker** (`engine/urls.py`)
Extracts every link and checks it against a list of official domains. It flags brand impersonation (`sbi-yono-kyc.xyz`), misspellings (`netflx`, `amaz0n`), fake government sites (real ones end in `.gov.in`), scam keywords in domains, URL shorteners, high-risk endings and raw IP addresses. Links to official sites lower the risk.

**3. AI classifier** (`engine/classifier.py`, `train_model.py`)
A TF-IDF (word and character n-grams) + Logistic Regression model trained on Indian scam examples, the UCI SMS Spam Collection (5,574 messages) and the user's own corrections, which are weighted higher.

**4. Cautious scorer** (`engine/scorer.py`)
- A single strong red flag (for example, asking for an OTP) is enough for a **SCAM** verdict.
- The AI model can only **raise** the risk, never lower it, so an unfamiliar scam style is never hidden by a model that hasn't seen it.
- Weak signals on their own (a phone number, the word "today") do not trigger warnings, so everyday family messages stay green.

---

## Accuracy

Measured on **275 hand-labelled messages** (`tests/*.csv`) covering banking, KYC, utility, courier, digital-arrest, job, investment, loan, prize and family-impersonation scams, alongside everyday personal, bank and service messages.

| Metric | Result |
|---|---|
| Scams correctly flagged as **SCAM** | **155 / 155** |
| Scams wrongly marked safe | **0** |
| Normal messages correctly marked safe | **119 / 120** |

The test set reflects scam formats known at the time of writing. New scam styles appear constantly, which is why the app learns from user corrections.

Run the test yourself:

```bash
python -m tests.test_engine
```

---

## Installation

**Requirements:** Windows 10 or 11, Python 3.10 or 3.11, a microphone (optional, for voice input).

```bash
# 1. Clone the repository
git clone https://github.com/YASHWANTHSANJAI/SCAMSHIELD.git
cd SCAMSHIELD

# 2. Create and activate a virtual environment
python -m venv venv
venv\Scripts\activate

# 3. Install dependencies
python -m pip install --upgrade pip
pip install -r requirements.txt

# 4. Train the AI model (about a minute; the app also does this on first launch)
python train_model.py
```

The first time **Speak** is used, the speech recognition model is downloaded automatically (an internet connection is needed once).

---

## Usage

**Desktop app (recommended)**
Double-click **`Start ScamShield.bat`**, or run **`Create Desktop Shortcut.bat`** once to add a ScamShield icon to the desktop. You can also start it from a terminal:

```bash
python scamshield_app.py
```

On first launch, a short setup asks for the user's name, a trusted family member's name and WhatsApp number, the speaking language, text size and theme. All of these can be changed later in **Settings**.

**Command-line version**

```bash
python cli.py
```

---

## Project structure

```
SCAMSHIELD/
├── scamshield_app.py            # Desktop app (CustomTkinter)
├── cli.py                       # Command-line version
├── train_model.py               # Trains the AI classifier
├── Start ScamShield.bat         # Double-click launcher
├── Create Desktop Shortcut.bat  # Adds a desktop icon
├── engine/
│   ├── rules.py                 # Red-flag rule engine
│   ├── urls.py                  # Link and domain checker
│   ├── classifier.py            # Loads the trained model
│   └── scorer.py                # Cautious scoring and spoken replies
├── voice/
│   └── speech.py                # Microphone, speech-to-text, text-to-speech
├── data/
│   ├── india_messages.csv       # Indian scam and safe examples
│   ├── SMSSpamCollection        # UCI SMS Spam Collection
│   └── trusted_domains.json     # Official domains, brands, risky endings
├── tests/                       # Labelled test messages and accuracy test
├── assets/                      # App icon
├── docs/screenshots/            # README images
├── model/                       # Trained model (created locally, not committed)
└── user_data/                   # Settings, history, feedback (local only, not committed)
```

---

## Tech stack

| Area | Technology |
|---|---|
| Language | Python 3 |
| Interface | CustomTkinter |
| Machine learning | scikit-learn, pandas, NumPy, joblib |
| Link analysis | tldextract, RapidFuzz |
| Speech-to-text | faster-whisper, sounddevice |
| Text-to-speech | pyttsx3 |

---

## Privacy

ScamShield runs **entirely on the user's computer**. Messages, settings, history and feedback are stored locally in `user_data/` and are never uploaded. The only network use is the one-time download of the speech model, and opening WhatsApp or the cyber crime portal when the user taps those buttons.

## Limitations

- Detection is based on patterns, link analysis and a statistical model. It cannot verify who actually sent a message.
- Very new or unusual scam formats may only receive a **BE CAREFUL** warning until the user corrects it.
- Tamil and Hindi speech is translated to English before checking; typed messages work best in English or Hinglish/Tanglish.
- Currently packaged for Windows.

## Roadmap

- [x] Rule engine, link checker and AI classifier
- [x] Elderly-friendly desktop app with voice input and output
- [x] Personal setup, family WhatsApp button, learning from corrections
- [ ] Screenshot input (OCR) for image-based messages
- [ ] Replies spoken in Tamil and Hindi
- [ ] Android app
- [ ] Standalone Windows installer (.exe)

## Credits

- **SMS Spam Collection:** Tiago A. Almeida and José María Gómez Hidalgo, [UCI Machine Learning Repository](https://archive.ics.uci.edu/dataset/228/sms+spam+collection), licensed CC BY 4.0.
- Speech recognition by [faster-whisper](https://github.com/SYSTRAN/faster-whisper); interface by [CustomTkinter](https://github.com/TomSchimansky/CustomTkinter).

## Disclaimer

ScamShield is an awareness and decision-support tool. It does not replace official advice from banks or law enforcement. If you have shared details or lost money, **call 1930 immediately** or report at **[cybercrime.gov.in](https://cybercrime.gov.in)**.

---

<div align="center">

Built by **Yashwanth Sanjai S** · Released under the [MIT License](LICENSE)

</div>
