"""
scorer.py - Combines rules + links + AI model into one verdict (v2).

CAUTIOUS DESIGN:
  - The AI model can only RAISE the risk, never lower it.
    (A small model that hasn't seen a new scam style must not hide it.)
  - Any single strong red flag means SCAM.
  - Weak signals alone (just a phone number, or the word "today") stay SAFE,
    so normal family messages are not flagged.
  - Personal trusted contacts and words (from the user's settings) lower the risk
    a little, but can never override a strong red flag.
"""

from .rules import check_rules
from .urls import check_urls
from .classifier import scam_probability

SCAM_THRESHOLD = 45
CAREFUL_THRESHOLD = 25
STRONG_WEIGHT = 45
WEAK_RULES = {"urgency", "call_number", "click_link", "impersonation", "congrats", "new_number"}


def analyse(text: str, settings: dict | None = None):
    settings = settings or {}
    text = (text or "").strip()
    if len(text) < 4:
        return {"verdict": "EMPTY", "score": 0, "reasons": [], "matched_rules": [],
                "reply": "I did not get any message. Please paste or speak the message again."}

    rule_hits = check_rules(text)
    url_points, url_reasons, urls = check_urls(text)
    prob = scam_probability(text)

    rule_points = sum(h["weight"] for h in rule_hits)

    # AI model: only adds risk (0 .. +30) when it is fairly sure
    # (alone it can reach at most +20, so it never raises an alarm by itself;
    #  together with a red flag or a link it can add up to +30)
    ml_points = 0
    if prob is not None and prob > 0.6:
        ml_points = round((prob - 0.6) / 0.4 * 30)
        if not rule_hits and not urls:
            ml_points = min(ml_points, 20)

    score = rule_points + url_points + ml_points

    strong = any(h["weight"] >= STRONG_WEIGHT for h in rule_hits)
    only_weak = rule_hits and all(h["name"] in WEAK_RULES for h in rule_hits)

    # Personal trust: a known sender name / word lowers risk slightly
    lowered = text.lower()
    trusted_words = [w.strip().lower() for w in settings.get("trusted_words", []) if w.strip()]
    if any(w in lowered for w in trusted_words) and not strong:
        score -= 15

    score = max(0, min(100, score))

    if strong or score >= SCAM_THRESHOLD:
        verdict = "SCAM"
        score = max(score, SCAM_THRESHOLD)
    elif score >= CAREFUL_THRESHOLD:
        verdict = "SUSPICIOUS"
    else:
        verdict = "SAFE"

    # Weak-only messages without links stay safe (e.g. "Dinner tonight, call me")
    if verdict in ("SUSPICIOUS", "SCAM") and not strong and only_weak and not urls \
            and score < 60 and (prob is None or prob < 0.9):
        verdict = "SAFE"

    hits_sorted = sorted(rule_hits, key=lambda h: -h["weight"])
    reasons = [h["reason"] for h in hits_sorted] + url_reasons

    return {
        "verdict": verdict,
        "score": score,
        "rule_points": rule_points,
        "url_points": url_points,
        "ml_points": ml_points,
        "ml_probability": prob,
        "urls": urls,
        "matched_rules": [h["name"] for h in hits_sorted],
        "reasons": reasons,
        "reply": build_reply(verdict, hits_sorted, reasons, urls, settings),
        "short": build_short(verdict, hits_sorted, urls),
    }


def _helpline(settings):
    family = settings.get("family_name")
    phone = settings.get("family_phone")
    msg = ""
    if family:
        msg += f"If you are unsure, call {family}" + (f" on {phone}" if phone else "") + ". "
    msg += "If you already shared details or paid money, call 1930 now. It is the free cyber crime helpline."
    return msg


def _greeting(settings):
    name = settings.get("user_name")
    return f"{name}, " if name else ""


def build_short(verdict, hits, urls):
    if verdict == "SCAM":
        return hits[0]["headline"] if hits else "This link looks fake."
    if verdict == "SUSPICIOUS":
        return "This message has warning signs."
    return "No scam signs found."


def build_reply(verdict, hits, reasons, urls, settings):
    hi = _greeting(settings)

    if verdict == "SCAM":
        headline = hits[0]["headline"] if hits else "This message looks like a scam."
        parts = [f"{hi}be careful. {headline}"]
        parts += reasons[:2]
        if urls:
            parts.append("Do not click the link.")
        parts.append("Do not reply, do not call back, and never share any OTP or PIN.")
        parts.append(_helpline(settings))
    elif verdict == "SUSPICIOUS":
        parts = [f"{hi}please be careful. This message has some warning signs."]
        parts += reasons[:2]
        family = settings.get("family_name")
        parts.append(f"Before doing anything, check with {family} or your bank." if family
                     else "Before doing anything, check with a family member or your bank.")
    else:
        parts = [f"{hi}I did not find common scam signs in this message."]
        parts.append("Still, never share your OTP or PIN with anyone, and if it asks for money, check first.")

    return " ".join(parts)
