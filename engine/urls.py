"""
urls.py - Finds links in a message and checks if they look fake (v2).

Checks:
  - official domains (sbi.co.in) -> lowers the risk
  - brand names inside a fake domain (sbi-kyc-update.xyz)
  - misspelt brands (netflx-billing.com, amaz0n.in)
  - fake government sites (pmkisan-gov.online - real ones end in .gov.in)
  - scammy words in the domain (kyc, verify, reward, refund ...)
  - shorteners (bit.ly), risky endings (.xyz), raw IP addresses
  - any unknown link gets a small caution score
"""

import json
import re
from pathlib import Path

import tldextract
from rapidfuzz import fuzz

_extract = tldextract.TLDExtract(suffix_list_urls=())  # works offline

DATA_FILE = Path(__file__).resolve().parent.parent / "data" / "trusted_domains.json"
with open(DATA_FILE, encoding="utf-8") as f:
    _DATA = json.load(f)

TRUSTED = _DATA["trusted"]                      # {"sbi.co.in": "SBI", ...}
BRANDS = {k.lower(): v for k, v in _DATA["brands"].items()}  # {"sbi": "sbi.co.in", ...}
SHORTENERS = set(_DATA["shorteners"])
RISKY_TLDS = set(_DATA["risky_tlds"])


class Reason(str):
    """An English reason that also carries a code, so the app can show it
    in any language: Reason("text", "url_brand", brand="SBI")."""

    def __new__(cls, text, code, **params):
        obj = str.__new__(cls, text)
        obj.code = code
        obj.params = params
        return obj
SCAM_WORDS = _DATA["scam_words"]

URL_RE = re.compile(
    r"((?:https?://)?(?:www\.)?[a-z0-9][a-z0-9\-]*(?:\.[a-z0-9\-]+)+(?:/[^\s]*)?)",
    re.IGNORECASE,
)
IP_RE = re.compile(r"^(?:https?://)?\d{1,3}(?:\.\d{1,3}){3}")


def find_urls(text: str):
    urls = []
    for m in URL_RE.finditer(text):
        u = m.group(1).rstrip(".,)!?")
        if IP_RE.match(u):
            urls.append(u)
            continue
        ext = _extract(u)
        if not (ext.suffix and ext.domain):
            continue
        if ext.domain.isdigit():           # "Rs.500", "10.30"
            continue
        # skip things like "A/c" or "e.g" - require a real-looking suffix
        if len(ext.domain) < 2:
            continue
        urls.append(u)
    return urls


def _is_trusted(registered: str, full_host: str):
    if registered in TRUSTED:
        return TRUSTED[registered]
    for dom, name in TRUSTED.items():
        if full_host == dom or full_host.endswith("." + dom):
            return name
    # any real Indian government site
    if full_host.endswith(".gov.in") or full_host.endswith(".nic.in"):
        return "Government of India"
    return None


def check_url(url: str):
    """Return (risk_points, [reasons]) for one URL."""
    lower = url.lower()

    if IP_RE.match(lower):
        return 50, [Reason(f"The link {url} uses numbers instead of a website name. Real companies never do this.", "url_ip")]

    ext = _extract(lower)
    registered = f"{ext.domain}.{ext.suffix}"
    full_host = ".".join(p for p in [ext.subdomain, ext.domain, ext.suffix] if p)

    owner = _is_trusted(registered, full_host)
    if owner:
        return -15, [Reason(f"The link goes to the official {owner} website.", "url_official", owner=owner)]

    points = 10  # unknown website: small caution by default
    reasons = []
    host_words = re.split(r"[.\-]", full_host)
    joined = full_host.replace("-", "").replace(".", "")

    # 1. Brand name used in a domain that does not belong to the brand
    brand_hit = None
    for brand, official in BRANDS.items():
        if len(brand) >= 4 and brand in joined:
            brand_hit = (brand, official)
        elif len(brand) >= 3 and brand in host_words:
            brand_hit = (brand, official)
        if brand_hit:
            break
    # 2. Misspelt brand (netflx, amaz0n, paytrn)
    if not brand_hit:
        for word in host_words:
            w = word.replace("0", "o").replace("1", "l")
            if len(w) < 4:
                continue
            for brand, official in BRANDS.items():
                if len(brand) >= 5 and fuzz.ratio(w, brand) >= 80:
                    brand_hit = (brand, official)
                    break
            if brand_hit:
                break
    if brand_hit:
        points += 45
        reasons.append(Reason(
            f"The link pretends to be {brand_hit[0].upper()}, but the real website is {brand_hit[1]}.",
            "url_brand", brand=brand_hit[0].upper(), official=brand_hit[1]))

    # 3. Pretends to be government
    if "gov" in host_words or "govt" in host_words or "gov" in ext.domain:
        points += 40
        reasons.append(Reason("The link pretends to be a government website. Real ones end in .gov.in.", "url_gov"))

    # 4. Scam words in the address
    found = [w for w in SCAM_WORDS if w in joined]
    if found:
        points += 20
        reasons.append(Reason(f"The website name contains words like '{found[0]}', which scam sites use to look official.",
                              "url_words", word=found[0]))

    if registered in SHORTENERS:
        points += 30
        reasons.append(Reason("The link is shortened, which hides where it really goes.", "url_short"))

    if ext.suffix.split(".")[-1] in RISKY_TLDS:
        points += 20
        reasons.append(Reason(f"The link ends in '.{ext.suffix}', which scammers often use.", "url_tld", tld=ext.suffix))

    if full_host.count("-") >= 2:
        points += 10

    return points, reasons


def check_urls(text: str):
    """Return (total_points, [reasons], [urls])."""
    urls = find_urls(text)
    total, reasons = 0, []
    for u in urls:
        p, r = check_url(u)
        total += p
        reasons.extend(r)
    return total, reasons, urls
