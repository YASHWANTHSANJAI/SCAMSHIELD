<div align="center">

<img src="assets/scamshield.png" alt="ScamShield logo" width="96">

# ScamShield

**A voice-enabled scam detector built for elderly users in India, now in 10 Indian languages.**

Paste or speak a suspicious SMS, WhatsApp message, email or call script, and ScamShield explains, in plain language and out loud, whether it is a scam and exactly what to do next.

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![Platform](https://img.shields.io/badge/Platform-Windows-0078D6?logo=windows&logoColor=white)
![scikit-learn](https://img.shields.io/badge/ML-scikit--learn-F7931E?logo=scikitlearn&logoColor=white)
![Speech](https://img.shields.io/badge/Speech-faster--whisper-6E40C9)
![Languages](https://img.shields.io/badge/Languages-10%20Indian-FF9933)
![Version](https://img.shields.io/badge/Version-3.2-ff4d5e)
![License](https://img.shields.io/badge/License-MIT-green)

</div>

---

## Table of contents

- [The problem](#the-problem)
- [The solution](#the-solution)
- [Screenshots](#screenshots)
- [What's new in v3](#whats-new-in-v3)
- [Key features](#key-features)
- [Languages](#languages)
- [Customisation](#customisation)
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

1. **Show the message:** paste it, or press **Speak** and read it aloud in any of 10 Indian languages.
2. **Get a clear verdict:** 🔴 **SCAM**, 🟡 **BE CAREFUL** or 🟢 **LOOKS SAFE**, explained and spoken aloud in the user's own language.
3. **Know what to do:** simple next steps, a one-tap button to ask a family member on WhatsApp, and the national cyber crime helpline **1930**.

> *"Paati, be careful. This looks like a fake KYC update message. Banks never ask for this through an SMS link. Do not click the link. If you are unsure, call Yashwanth."*

---

## Screenshots

| Home | Scam detected |
|:---:|:---:|
| <img src="docs/screenshots/home.png" width="420"> | <img src="docs/screenshots/scam.png" width="420"> |
| **Safe message (Nano Arc, aurora banner)** | **Be careful (Bleeding Edge, grid banner)** |
| <img src="docs/screenshots/safe.png" width="420"> | <img src="docs/screenshots/careful.png" width="420"> |
| **10 languages and natural voices** | **8 nanotech themes, accent colours, fonts and 4 text sizes** |
| <img src="docs/screenshots/languages.png" width="420"> | <img src="docs/screenshots/themes.png" width="420"> |
| **Welcome setup** | **History** |
| <img src="docs/screenshots/welcome.png" width="420"> | <img src="docs/screenshots/history.png" width="420"> |

---

## What's new in v3.1: the nanotech theme

ScamShield now wears the same fluid nanotech theme as Yashwanth's other projects (SeniorConnect, BookCycle), with the same level of customisation:

- **7 suit themes + High Contrast:** Mark 85, Nano Arc, Bleeding Edge, Rescue, Vibranium, Stealth, Liquid Silver (light) and the High Contrast theme for low vision.
- **Any accent colour:** pick a quick colour or the **+** button to choose your own.
- **Animated top banner:** drifting nanoparticles that link up and follow the mouse, a flowing aurora, a blueprint grid or a plain look, with a spark that runs along the bottom edge and a turning ring around the logo.
- **4 display fonts** (Rajdhani, Orbitron, Exo 2, Space Grotesk, bundled offline) or the original easy-to-read font. Indian languages always use the easy-to-read font so every letter displays correctly.
- **Corner shape** (Round, Balanced, Sharp) and **animation speed** (Full, Calm, Off).
- **Settings slide in inside the window** (no extra window) and every choice changes the home screen instantly. A colour change spreads across the screen in a circular wave.
- **Full-page nanotech background:** the animated particles, aurora or grid now fill the whole window behind the content, not just the banner.
- Verdict colours stay red, amber and green in every theme, so a scam is always easy to recognise.
- Old v3.0 theme choices are carried over automatically.

## What's new in v3

- **10 Indian languages:** English, Tamil, Hindi, Telugu, Malayalam, Kannada, Bengali, Marathi, Gujarati and Punjabi. Every screen, verdict, reason and piece of advice is translated.
- **Scam detection in native scripts:** messages written in தமிழ், हिन्दी, తెలుగు, മലയാളം, ಕನ್ನಡ, বাংলা, मराठी, ગુજરાતી and ਪੰਜਾਬੀ are checked directly. Spoken messages are also translated to English, so the full rule engine checks them too.
- **Natural Indian voices:** answers are read aloud with neural voices in the chosen language (female or male, three speeds).
- **A completely redesigned interface:** colourful gradient header, large rounded cards, a clear 1-2 flow, a colour-coded risk meter, numbered steps and custom-drawn icons.
- **Much more customisation:** 8 themes, 4 text sizes, simple mode, up to 3 family contacts, voice and speed, warning sound, history control and trusted senders.

---

## Key features

| Feature | Description |
|---|---|
| **Elderly-friendly interface** | Colourful, calm design with large rounded buttons, four text sizes, eight themes including High Contrast, and a simple mode |
| **10 languages** | The whole app, every verdict and every explanation in English, Tamil, Hindi, Telugu, Malayalam, Kannada, Bengali, Marathi, Gujarati or Punjabi |
| **Voice input** | Speak the message in any of the 10 languages; speech is transcribed offline with faster-whisper |
| **Voice output** | The verdict, reasons and advice are read aloud with natural Indian neural voices, with a choice of female or male voice and three speeds |
| **Explainable verdicts** | Every result shows *"Why I think so"* and *"What to do"* in plain language, never just a score |
| **Personalisation** | Greets the user by name and suggests the family member they trust when unsure |
| **Ask family** | Sends the suspicious message and the verdict to one of up to three family members on WhatsApp in one tap |
| **Learns from corrections** | "It was a scam" / "It was safe" feedback retrains the model on that user's own examples |
| **Report / 1930** | Opens the national cyber crime portal and shows the helpline number |
| **History** | Keeps a list of previously checked messages |
| **Warning sound** | An optional alert tone when a scam is detected |
| **Cautious by design** | Built so that a scam is never quietly marked safe (see below) |

---

## Languages

| Language | Interface | Typed messages (native script) | Voice input | Spoken answers |
|---|:---:|:---:|:---:|:---:|
| English | ✅ | ✅ (full engine) | ✅ | ✅ |
| தமிழ் Tamil | ✅ | ✅ | ✅ | ✅ |
| हिन्दी Hindi | ✅ | ✅ | ✅ | ✅ |
| తెలుగు Telugu | ✅ | ✅ | ✅ | ✅ |
| മലയാളം Malayalam | ✅ | ✅ | ✅ | ✅ |
| ಕನ್ನಡ Kannada | ✅ | ✅ | ✅ | ✅ |
| বাংলা Bengali | ✅ | ✅ | ✅ | ✅ |
| मराठी Marathi | ✅ | ✅ | ✅ | ✅ |
| ગુજરાતી Gujarati | ✅ | ✅ | ✅ | ✅ |
| ਪੰਜਾਬੀ Punjabi | ✅ | ✅ | ✅ | ✅ |

- **Typed messages** in Indian scripts are checked by native-language keyword rules (`engine/rules_indic.py`) for OTP requests, KYC updates, account-block threats, disconnection threats, prizes, police threats, fees, loans, jobs, money requests and more. Hinglish and Tanglish written in English letters go through the full English engine.
- **Spoken messages** are transcribed in the speaker's language *and* translated to English, so both the native rules and the full English engine check them.
- **Spoken answers** use Microsoft neural voices through `edge-tts`, which needs an internet connection. Each sentence is cached once spoken. Without internet, the app falls back to the offline Windows voice in English.
- Translations live in `i18n/<code>.json`. Adding a language means adding one file; anything missing falls back to English.

---

## Customisation

Everything is in **Settings**. It slides in as a panel on the right of the main window (no new window opens), and every choice is applied to the home screen instantly, so you can watch the look change as you pick. It has four big tabs:

![Settings panel](docs/screenshots/settings.png)


| Tab | Options |
|---|---|
| **Me & family** | Your name (used in greetings and spoken answers) and up to 3 family members with WhatsApp numbers |
| **Language & voice** | App language, female or male voice, slow, normal or fast speech, read answers aloud automatically, a *Test voice* button, and fast or more accurate speech recognition |
| **Look** | 8 nanotech themes (Mark 85, Nano Arc, Bleeding Edge, Rescue, Vibranium, Stealth, Liquid Silver and High Contrast), any accent colour, 5 fonts, corner shape, animation speed, banner background (particles, aurora, grid or plain), 4 text sizes (Medium to Huge) with a live preview, and simple mode |
| **Safety** | Warning sound for scams, keep or clear history, and trusted names and senders |

The language can also be changed at any time with the language button in the header.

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

**1. Rule engine** (`engine/rules.py`, `engine/rules_indic.py`)
More than 20 groups of red-flag patterns written from real Indian scam formats: requests for OTP, PIN, CVV or card numbers; "scan this QR / enter your PIN to receive money"; remote-access apps (AnyDesk, TeamViewer, APK files); digital-arrest and police threats; fees to release prizes, loans or parcels; fake jobs and investment schemes; family-emergency impersonation; KYC, PAN and Aadhaar updates; electricity and gas disconnection threats; and more. Patterns cover English, Hinglish and Tanglish, plus native-script keywords in 9 Indian languages. Safety advice such as *"Never share your OTP"* is recognised and not treated as a red flag.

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

Measured on **322 hand-labelled messages** (`tests/*.csv`) covering banking, KYC, utility, courier, digital-arrest, job, investment, loan, prize and family-impersonation scams, alongside everyday personal, bank and service messages. This includes 47 messages in 9 Indian scripts.

| Metric | Result |
|---|---|
| Scams correctly flagged as **SCAM** | **184 / 184** |
| Scams wrongly marked safe | **0** |
| Normal messages correctly marked safe | **137 / 138** |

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

The first time **Speak** is used, the speech recognition model is downloaded automatically (an internet connection is needed once). Spoken answers in Indian languages need internet; offline, answers are read in English.

---

## Usage

**Desktop app (recommended)**
Double-click **`Start ScamShield.bat`**, or run **`Create Desktop Shortcut.bat`** once to add a ScamShield icon to the desktop. You can also start it from a terminal:

```bash
python scamshield_app.py
```

On first launch, a short welcome asks the user to pick a language from big tiles, then for their name and a trusted family member's WhatsApp number. Everything can be changed later in **Settings**.

**Command-line version**

```bash
python cli.py
```

---

## Project structure

```
SCAMSHIELD/
├── scamshield_app.py            # Desktop app (CustomTkinter, v3 design)
├── cli.py                       # Command-line version
├── train_model.py               # Trains the AI classifier
├── Start ScamShield.bat         # Double-click launcher
├── Create Desktop Shortcut.bat  # Adds a desktop icon
├── engine/
│   ├── rules.py                 # Red-flag rule engine
│   ├── rules_indic.py           # Native-script rules for 9 Indian languages
│   ├── urls.py                  # Link and domain checker
│   ├── classifier.py            # Loads the trained model
│   └── scorer.py                # Cautious scoring and spoken replies
├── voice/
│   └── speech.py                # Microphone, speech-to-text, neural voices
├── ui/
│   ├── theme.py                 # Nanotech suit themes, accents, fonts, shapes
│   ├── icons.py                 # Icons drawn in code (no image files)
│   └── i18n.py                  # Loads translations
├── i18n/                        # en, ta, hi, te, ml, kn, bn, mr, gu, pa (.json)
├── data/
│   ├── india_messages.csv       # Indian scam and safe examples
│   ├── SMSSpamCollection        # UCI SMS Spam Collection
│   └── trusted_domains.json     # Official domains, brands, risky endings
├── tests/                       # Labelled test messages and accuracy test
├── assets/                      # App icon and bundled display fonts
├── docs/screenshots/            # README images
├── model/                       # Trained model (created locally, not committed)
└── user_data/                   # Settings, history, feedback (local only, not committed)
```

---

## Tech stack

| Area | Technology |
|---|---|
| Language | Python 3 |
| Localisation | JSON translation files for 10 languages |
| Interface | CustomTkinter, Pillow (custom-drawn icons and gradients) |
| Machine learning | scikit-learn, pandas, NumPy, joblib |
| Link analysis | tldextract, RapidFuzz |
| Speech-to-text | faster-whisper, sounddevice |
| Text-to-speech | edge-tts neural voices + pygame (online), pyttsx3 (offline fallback) |

---

## Privacy

ScamShield runs **entirely on the user's computer**. Messages, settings, history and feedback are stored locally in `user_data/` and are never uploaded. Message checking never uses the internet. Network use is limited to the one-time download of the speech model, generating spoken answers in Indian languages (only the app's answer text is sent to the voice service, never the user's message), and opening WhatsApp or the cyber crime portal when the user taps those buttons.

## Limitations

- Detection is based on patterns, link analysis and a statistical model. It cannot verify who actually sent a message.
- Very new or unusual scam formats may only receive a **BE CAREFUL** warning until the user corrects it.
- Native-script detection uses keyword rules and has been tested on a limited set of messages. Feedback from native speakers is very welcome. Speaking the message gives the strongest check, because it is also translated to English.
- Indian-language voices need an internet connection.
- Currently packaged for Windows.

## Roadmap

- [x] Rule engine, link checker and AI classifier
- [x] Elderly-friendly desktop app with voice input and output
- [x] Personal setup, family WhatsApp button, learning from corrections
- [ ] Screenshot input (OCR) for image-based messages
- [x] 10 Indian languages, natural voices, redesigned interface and themes (v3)
- [x] Nanotech theme with accent colours, fonts, shapes and animated banner (v3.1)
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
