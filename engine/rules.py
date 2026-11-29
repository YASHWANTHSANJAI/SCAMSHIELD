"""
rules.py - Red-flag rule engine for ScamShield (v2).

Built to be CAUTIOUS: it is much better to warn about a safe message
than to call a scam "safe". One strong red flag (asking for OTP/PIN,
remote-control apps, "scan QR to receive money", police threats)
is enough to mark a message as a scam on its own.

Covers English, Hinglish (Hindi in English letters) and Tanglish
(Tamil in English letters) phrases.
"""

import re

from .rules_indic import check_indic

# weight >= 45 : strong red flag, enough for SCAM on its own
# weight 20-40 : medium red flag
# weight < 20  : weak red flag, adds up with others

RULES = [
    # ---------- STRONG ----------
    {
        "name": "sensitive_info",
        "weight": 60,
        "headline": "This message is asking for your OTP, PIN or card details.",
        "reason": "It asks for your OTP, PIN, password or card number. No real bank, company or officer will ever ask for these.",
        "patterns": [
            r"\b(share|send|tell|give|provide|forward|enter|confirm|type|read|say|submit|reply with)\b.{0,40}\b(otp|o\.t\.p|pin|mpin|upi pin|cvv|password|passcode|card number|card no|16[\s-]?digit|expiry date|verification code|security code|\d[\s-]?digit code|code (you )?(received|got)|code sent|account number|a/c number|date of birth|dob|aadhaar number|aadhar number|atm pin)\b",
            r"\b(tell|share|read|give|send|forward|say)\b\s+(me|us)?\s*(that|the|this)\s+(number|code|otp|digits)\b",
            r"\b(verification|security|confirmation)\s+(number|code)\b.{0,60}\b(tell|share|give|send|read|say)\b",
            r"\b(number|code|otp)\b.{0,20}\b(aaya|aayega|aaya hoga|vandhuruku|vandhurukum|vanthuruku)\b",
            r"\b(wo|woh|vo|athai|adha)\s+(bata|batao|bata dijiye|bata do|bataiye|sollunga|sollu|share)\b",
            r"\b(number|code|otp)\b.{0,20}\b(bata dijiye|bata do|batao|bataiye|sollunga)\b",
            r"\b(code|otp|number)\b.{0,60}\b(tell me|tell us|share it|share that|give me|send me|read it|read out|tell it)\b",
            r"\b(otp|cvv|upi pin|card number|16[\s-]?digit|expiry date|verification code)\b.{0,40}\b(share|send|tell|give|provide|enter|confirm|batao|bhejo|sollunga|anuppunga)\b",
            r"\b(code|otp)\b.{0,30}\b(by mistake|wrongly|accidentally)\b",
            r"\b(bank details|account details|card details|payment info|payment details|login details|net ?banking details|uan password|atm pin)\b",
            r"\b(number|digits|details|numbers)\b.{0,10}\b(on|of|behind)\b.{0,10}\b(your|the)\b.{0,10}\b(card|atm card|debit card|credit card)\b",
            r"\b(share|tell|send|forward|give)\b\s+(it|this|that|the same|the code)\b.{0,30}\b(agent|executive|officer|us|me|caller|representative|helpdesk|team)\b",
        ],
    },
    {
        "name": "receive_money_trick",
        "weight": 60,
        "headline": "This is a 'scan or enter PIN to receive money' trick.",
        "reason": "It asks you to scan a QR code or enter your PIN to RECEIVE money. You never need a PIN or QR scan to receive money; doing it sends money out of your account.",
        "patterns": [
            r"\b(enter|type|put)\b.{0,25}\b(pin|upi pin|mpin)\b.{0,30}\b(receive|get|credit|accept|claim)",
            r"\bscan\b.{0,40}\b(receive|get|refund|cashback|payment|credit|claim)",
            r"\bqr\s*code\b.{0,40}\b(receive|refund|cashback|payment|pin)",
            r"\bscan\b.{0,20}\b(enter|type)\b.{0,15}\bpin\b",
            r"\b(approve|accept)\b.{0,30}\b(pin|request|collect)\b",
            r"\b(send|sent|transferred|credited|paid)\b.{0,40}\b(by mistake|accidentally|wrongly|galti se)\b",
            r"\b(accidentally|mistakenly|by mistake|galti se)\b.{0,20}\b(sent|transferred|paid)\b",
        ],
    },
    {
        "name": "remote_app",
        "weight": 60,
        "headline": "This message wants you to install an app that lets strangers control your phone.",
        "reason": "It asks you to install an app like AnyDesk or an APK file. This lets a stranger see and control your phone and bank apps.",
        "patterns": [
            r"\b(anydesk|any desk|teamviewer|team viewer|quicksupport|quick support|rustdesk|airdroid|screen ?share)\b",
            r"\bapk\b",
            r"\b(download|install)\b.{0,30}\b(app|application)\b.{0,30}\b(link|below|here|this)\b",
            r"\b(download|install)\b.{0,15}\b(this|the|our)\b.{0,10}\b(app|application)\b",
        ],
    },
    {
        "name": "police_threat",
        "weight": 55,
        "headline": "This looks like a fake police, courier or 'digital arrest' threat.",
        "reason": "It threatens police, arrest, drugs in a parcel or a legal case. Real police never call or message like this and never ask for money to settle a case.",
        "patterns": [
            r"\b(arrest|arrested|warrant|fir\b|cbi|ncb|ed officer|crime branch|cyber ?cell|cyber crime department|narcotics|money laundering|digital arrest|under investigation|court case|legal action|police case|police will)\b",
            r"\b(drugs|mdma|ganja|passports|illegal (items|activit\w*|use))\b",
            r"\b(case podu\w*|case podiduvanga|jail)\b",
            r"\b(police station|inspector|thana|police)\b.{0,100}\b(amount|money|paise|anupunga|anuppunga|send|pay|settle)\b",
            r"\b(court proceedings|licen[cs]e suspension)\b",
            r"\b(obscene|nude|objectionable)\s+(video|content|photos?|pictures?)\b",
            r"\b(parcel|courier|package|shipment)\b.{0,50}\b(seized|illegal|held by (police|customs))\b",
        ],
    },
    {
        "name": "fee_to_receive",
        "weight": 50,
        "headline": "This message asks you to pay a fee to get money or a prize.",
        "reason": "It asks you to pay a fee, tax or charge first to receive a loan, prize, refund, job or parcel. That is always a scam.",
        "patterns": [
            r"\b(processing|registration|file|customs|gst|clearance|redelivery|release|activation|verification|insurance|tax|security|joining|handling)\s+(fee|fees|charge|charges|amount|deposit)\b",
            r"\bpay\b.{0,40}\b(to (release|receive|claim|get|confirm|activate|unlock|unblock)|for (release|disbursal|delivery))\b",
        ],
    },
    {
        "name": "investment",
        "weight": 50,
        "headline": "This looks like a fake investment offer.",
        "reason": "It promises to double your money or guaranteed returns. No real investment can promise that.",
        "patterns": [
            r"\b(double|triple)\s+(your\s+)?(money|amount|investment)\b",
            r"\bguaranteed\b.{0,20}\b(returns?|profit|income)\b",
            r"\b\d+(\s*-\s*\d+)?\s*%\s*(profit|returns?)\b",
            r"\b(roz|daily|har din|dhinamum)\b.{0,20}\d+\s*%",
            r"\b(stock|share market|ipo|trading|vip|investment)\s+(group|tips|allocation|club|plan)\b",
            r"\b(profit kama|paisa double|institutional (account|app)|block trades?|learning group|analyst will guide|stock analyst|ipo at discount)\b",
            r"\b\d+(\.\d+)?\s*%\s*(daily|weekly|per day|every day|monthly)\s*(profit|returns?|income|interest)?\b",
            r"\b(daily|weekly)\s+(profit|returns?)\b",
            r"\b(investment app|minimum investment|invest now)\b",
            r"\binvest\b.{0,30}\b(get|earn|receive)\b.{0,30}\b(\d|rs|₹|lakh|crore)",
            r"\b(trading|stock tips|crypto|bitcoin|forex)\b.{0,40}\b(group|profit|double|join|guaranteed|earn)",
        ],
    },
    {
        "name": "family_emergency",
        "weight": 40,
        "headline": "This could be someone pretending to be your family member.",
        "reason": "It says it's a family member with a new number or in trouble. Scammers pretend to be children or grandchildren. Call them on their OLD number to check.",
        "patterns": [
            r"\b(mushkil mein|musibat mein|pareshani mein|kashtathula|problem aagiduchu)\b",
            r"\b(new (number|phone|no\.?)|naya number|nayi number|pudhu number)\b.{0,200}\b(pay|payment|money|paise|amount|venum|transfer|send|favou?r|anupunga|anuppunga|account ku|bhej|urgent\w*|\d{4,})\b",
            r"\b(pay|payment|money|paise|amount|venum|transfer|favou?r|\d{4,})\b.{0,200}\b(new (number|phone)|naya number|pudhu number)\b",
            r"\b(accident|hospital|surgery|operation)\b.{0,80}\b(advance|money|paise|amount|gpay|phonepe|paytm|send|transfer|kar do|anupunga|anuppunga|hazaar|thousand|\d{4,})\b",
            r"\b(mat batana|kisi ko mat|kisi ko na|yaarukum sollatheenga|yaarkittayum sollatheenga|keep it secret|don'?t tell anyone)\b",
            r"\bmy (old )?(phone|mobile)\b.{0,20}\b(lost|broke|broken|fell|stolen|damaged|not working)\b",
            r"\b(it'?s me|i'?m in trouble|i am in trouble|i need help|help me)\b",
            r"\bdon'?t tell (mom|dad|mum|amma|appa|anyone|papa|mummy)\b",
            r"\b(your (son|daughter|grandson|granddaughter|husband|wife))\b.{0,40}\b(arrested|accident|hospital|trouble|police)\b",
        ],
    },
    {
        "name": "fake_order_call",
        "weight": 50,
        "headline": "This looks like a fake order or payment message made to make you call.",
        "reason": "It talks about an order or payment you did not make and asks you to call a mobile number to cancel. That number belongs to scammers. Check in the official app instead.",
        "patterns": [
            r"\b(if not|not placed|not you|didn'?t (place|order|make)|not done by you|not made by you|not initiated by you)\b.{0,50}\b(call|contact|whatsapp|dial)\b.{0,20}(\+?91[\s-]?)?[6-9][\dX]{9}\b",
            r"\b(to cancel|for cancellation|for refund)\b.{0,30}\b(call|contact|whatsapp)\b.{0,20}(\+?91[\s-]?)?[6-9][\dX]{9}\b",
        ],
    },
    # ---------- MEDIUM ----------
    {
        "name": "challan",
        "weight": 30,
        "headline": "This looks like a fake traffic challan message.",
        "reason": "It talks about a traffic challan. Fake challan messages are common. Check challans only on the official echallan.parivahan.gov.in website, never through a link or number in a message.",
        "patterns": [r"\b(e-?)?challan\b", r"\btraffic (fine|challan|violation)\b"],
    },
    {
        "name": "kyc_update",
        "unless": [r"\b(successfully|has been completed successfully)\b"],
        "weight": 40,
        "headline": "This looks like a fake KYC update message.",
        "reason": "It asks you to update KYC, PAN or Aadhaar through a message. Banks and companies never ask for this through an SMS link or a phone call.",
        "patterns": [
            r"\b(e-?kyc|kyc)\b",
            r"\b(update|link|verify|submit|confirm)\b.{0,25}\b(pan|aadhaar|aadhar|pan number|pan card)\b",
            r"\b(pan|aadhaar|aadhar)\b.{0,30}\b(block|expire|suspend|deactivat|update|linked to)",
        ],
    },
    {
        "name": "account_threat",
        "weight": 35,
        "headline": "This message threatens to block your account.",
        "reason": "It threatens that your account, card, SIM or connection will be blocked or closed. Scammers use fear so you act without thinking.",
        "patterns": [
            r"\b(account|a/c|card|sim|number|connection|wallet|net ?banking|whatsapp|subscription|policy|service|fastag)\b.{0,40}\b(blocked|block|closed|suspended|suspension|locked|frozen|banned|disconnected|deactivated|blacklisted|on hold|terminated|expire[sd]?|stop working|restricted|misuse)\b",
            r"\b(band|block|bandh)\s+(ho|kar)\s+(jayega|jaega|diya jayega|denge)\b",
            r"\b(block|cut)\s+(aagidum|agidum|pannuvom|aakum)\b",
            r"\b(pension|subsidy|benefit|interest|ration|scholarship|salary)\b.{0,30}\b(will stop|stop|band|cancel\w*|discontinu\w*)\b",
            r"\bnot linked\b",
        ],
        "unless": [r"\b(successfully|as requested|as per your request|on your request|at your request)\b"],
    },
    {
        "name": "disconnection_threat",
        "weight": 30,
        "headline": "This looks like a fake electricity or gas disconnection message.",
        "reason": "It says your electricity, gas or water will be cut. Real boards never send this with a personal phone number or link.",
        "patterns": [
            r"\b(electricity|power|bijli|current|eb|gas|meter|water|supply|connection)\b.{0,50}\b(disconnect\w*|cut|cutoff|kaat|kat|stop|stopped|band)\b",
            r"\b(bill)\b.{0,30}\b(not|un)\s*(paid|updated)\b",
            r"\bmeter\b.{0,20}\bnot updated\b",
        ],
        "unless": [r"\b(maintenance|tank cleaning|cleaning|repair work|repairs|planned|shutdown|upgrade work|interrupted)\b"],
    },
    {
        "name": "disconnection_pay",
        "weight": 45,
        "headline": "This looks like a fake electricity, gas or connection cut-off message.",
        "reason": "It threatens to cut your connection and asks you to call a number, pay, or update something. Real boards never do this through a personal number or link.",
        "patterns": [
            r"\b(disconnect\w*|cut|kaat|deactivat\w*|stop)\b.{0,80}\b(call|contact|whatsapp|officer|update|pay now|recharge|link|click|download|number)\b",
            r"\b(bill|kyc|meter|update)\b.{0,60}\b(disconnect\w*|cut off|cut|kaat)\b",
        ],
        "unless": [r"\b(maintenance|tank cleaning|repair work|planned|shutdown)\b"],
    },
    {
        "name": "prize_offer",
        "unless": [r"\b(competition|tournament|school|class \d+|annual day|sports day|quiz|olympiad|trophy|medal|exam|match)\b"],
        "weight": 40,
        "headline": "This looks like a fake prize, gift or reward message.",
        "reason": "It says you won something or were selected for a free reward. You cannot win something you never entered.",
        "patterns": [
            r"\b(won|winner|you win|selected|eligible|lucky)\b.{0,50}\b(prize|lottery|lucky draw|reward|cash|cashback|gift|iphone|car|recharge|laptop|scratch|bonus|rs|inr|₹|crore|lakh|contest)\b",
            r"\bwin\s+(a|an)\b.{0,30}\b(iphone|car|prize|bike|scooter|tv|phone|gift|trip|laptop|cash)",
            r"\bclaim\b.{0,15}\b(your\s+)?(prize|reward|gift|cashback|refund|bonus|offer)\b",
            r"\b\d[\d,]*(th|st|nd|rd)\s+(visitor|customer|user)\b",
            r"\b(bumper draw|mega draw|chosen for|has been chosen)\b",
            r"\b(kbc|lucky draw|jackpot|scratch card|lottery)\b",
            r"\b(reward points|cashback|bonus)\b.{0,40}\b(expire|redeem|receive|claim|ready)\b",
            r"\bfree\b.{0,20}\b(recharge|laptop|phone|iphone|gift|data|scooter|ration)\b",
            r"\b(gift|parcel)\b.{0,40}\b(gold|dollars|pounds|jewellery|cash)\b",
        ],
    },
    {
        "name": "job_scam",
        "weight": 45,
        "headline": "This looks like a fake job offer.",
        "reason": "It offers easy money from home, for rating hotels or liking videos. These 'tasks' end with you paying money.",
        "patterns": [
            r"\b(earn|income|salary)\b.{0,30}\b\d[\d,]*\s*(-\s*\d[\d,]*)?\s*(/-)?\s*(per day|daily|a day|per hour|/day|/month|per month|weekly)\b",
            r"\b(part[\s-]?time|work[\s-]from[\s-]home|home based|data entry|review tasks?|daily payment|got your profile)\b",
            r"\b(like|rate|rating|review)\b.{0,20}\b(videos?|products?|hotels?|youtube|google maps?)\b",
            r"\b(simple|easy)\s+task\b",
            r"\b(prepaid|merchant|final|vip|combo|premium)\s+task\b",
            r"\btask\s*\d+\b",
            r"\b(unlock|release|complete)\b.{0,20}\bwithdrawal\b",
            r"\b(online job|flexible job|minutes a day|reply yes|recruitment team|hr team)\b",
        ],
    },
    {
        "name": "loan_scam",
        "weight": 35,
        "headline": "This looks like a fake loan offer.",
        "reason": "It offers an instant or pre-approved loan. Fake loan offers ask for fees or steal your details.",
        "patterns": [
            r"\b(pre-?approved|instant|without documents|no documents|0% interest|zero interest|no cibil)\b.{0,30}\b(loan|credit)\b",
            r"\bloan\b.{0,40}\b(without documents|instant|pre-?approved|0%|disbursal today)\b",
            r"\bcibil\b.{0,30}\b(fix|improve|repair|drop)",
        ],
    },
    {
        "name": "money_request",
        "weight": 30,
        "headline": "This message is asking you for money.",
        "reason": "It asks you to send or pay money, often by UPI. Never pay because of an unexpected message or call.",
        "patterns": [
            r"\b(send|transfer|pay|deposit|bhejo|anuppu)\b.{0,30}\b(rs\.?|inr|₹|amount|money|\d{4,}|\d+\s*(k|thousand|lakh))\b",
            r"\b(need|want)\b.{0,20}\b(rs\.?|₹|\d{4,}|money)\b.{0,30}\b(urgent\w*|immediately|today|now)\b",
            r"\b(to|on) this (upi|number|account)\b",
            r"\b\d{3,}\b.{0,15}\b(bhej do|bhejo|bhej dijiye|transfer kar do|anuppu|anuppunga)\b",
            r"\b(return it|send it back|refund it)\b",
            r"\b(pay|send|transfer)\b.{0,40}\b[\w.\-]{2,}@(ok\w+|ybl|paytm|upi|ibl|axl|apl|sbi|icici|hdfcbank)\b",
            r"\b(gpay|phonepe|paytm|upi)\s+(kar do|kardo|karo|kar dijiye|pannunga|panni vidunga)\b",
            r"\b(paise|paisa|amount|panam|kaasu)\b.{0,20}\b(bhej|bhejo|anupunga|anuppunga|anuppu|kudunga)\b",
        ],
        "unless": [r"\b(cash memo|against delivery|cash on delivery|on delivery|to (the )?delivery (person|boy|agent) only|at the counter)\b"],
    },
    {
        "name": "update_details",
        "weight": 35,
        "headline": "This message asks you to verify your account through a link.",
        "reason": "It asks you to verify, reactivate or update your account. Always open the official app yourself instead of using a link in a message.",
        "patterns": [
            r"\b(verify|reactivate|re-?activate|unlock|unblock|validate|confirm)\b.{0,25}\b(account|identity|card|details|login|number|wallet)\b",
            r"\b(update|confirm)\b.{0,15}\b(card|payment|billing)\b.{0,15}\b(details|info|information)\b",
            r"\b(unusual|suspicious) (login|activity|transaction)",
        ],
    },
    {
        "name": "impersonation",
        "weight": 20,
        "headline": "Someone in this message claims to be an official.",
        "reason": "It claims to be from a bank, customer care, TRAI, RBI or an officer. Anyone can type those words.",
        "patterns": [
            r"\b(this is|i am|i'm|calling from|from)\b.{0,15}\b(trai|rbi|customer care|bank|police|officer|telecom department|income tax|customs|army officer|government)\b",
            r"\b(rbi|trai)\s+(officer|department|notice)\b",
            r"\b(bank|head office|customer care)\s+se\s+bol\s+raha\b",
            r"\b(head office|branch manager|senior manager)\b",
        ],
    },
    {
        "name": "press_key",
        "weight": 35,
        "headline": "This looks like a scam robocall.",
        "reason": "It asks you to press a number to talk to an officer. These recorded calls connect you to scammers.",
        "patterns": [
            r"\bpress\s+\d\b",
        ],
    },
    {
        "name": "government_scheme",
        "weight": 30,
        "headline": "This looks like a fake government scheme message.",
        "reason": "It offers money or free items from a government scheme. Real schemes are on official .gov.in websites, not in random messages.",
        "patterns": [
            r"\b(yojana|scheme|pm kisan|subsidy|government grant)\b",
        ],
    },
    # ---------- WEAK ----------
    {
        "name": "new_number",
        "weight": 20,
        "headline": "Someone says this is their new number.",
        "reason": "It says this is a new number. Scammers pretend to be family with a 'new number', so call the person on their OLD number to check.",
        "patterns": [r"\b(my )?new (number|no\.?|phone)\b", r"\b(naya number|nayi number|pudhu number)\b"],
    },
    {
        "name": "congrats",
        "weight": 15,
        "headline": "This message congratulates you.",
        "reason": "It opens with 'Congratulations', which scam prize messages often do.",
        "patterns": [r"\b(congratulations|congrats|badhai ho)\b"],
    },
    {
        "name": "urgency",
        "weight": 20,
        "headline": "This message tries to rush you.",
        "reason": "It tries to rush you with a deadline. Scammers want you to panic and act fast.",
        "patterns": [
            r"\b(within|in)\s+\d+\s*(hours?|hrs?|minutes?|mins?)\b",
            r"\b(today|tonight|before midnight|aaj raat|aaj|indru)\b",
            r"\b(immediately|urgent\w*|asap|last warning|final notice|act now|last chance|limited (offer|time)|hurry|turant|jaldi|udane|seekiram)\b",
        ],
    },
    {
        "name": "call_number",
        "weight": 20,
        "headline": "This message asks you to call an unknown number.",
        "reason": "It asks you to call or WhatsApp a personal mobile number. Only use the number printed on your card or bill.",
        "patterns": [
            r"(\+?91[\s-]?)?[6-9]\d{9}\b",
            r"\b[6-9]\d{1,5}X{2,8}\d{1,4}\b",
            r"\b(call|contact|whatsapp|dial|talk to|speak to)\b.{0,20}\b(officer|executive|agent|our team|customer care|support)\b",
        ],
    },
    {
        "name": "click_link",
        "weight": 15,
        "headline": "This message pushes you to click a link.",
        "reason": "It pushes you to click a link.",
        "patterns": [
            r"\b(click|tap|open|visit|login|log in)\b.{0,20}\b(link|here|below|url|now)\b",
            r"\b(link par click|link click)\b",
            r"\b(telegram|t\.me)\b",
        ],
    },
]

_BY_NAME = {r["name"]: r for r in RULES}

_COMPILED = [
    (rule, [re.compile(p, re.IGNORECASE) for p in rule["patterns"]]) for rule in RULES
]

# Safety advice ("Never share your OTP") is a GOOD sign. We remove it
# before checking so it doesn't trigger the OTP rule.
_SAFE_PHRASES = re.compile(
    r"\b(do not|don'?t|never|not to|pls don'?t|please do not|please don'?t)\s+(share|disclose|tell|give|reveal)\b[^.\n]*"
    r"|\b(if not (done by )?you|not you\??),? (please )?(call|contact|sms)\b[^.\n]{0,10}\b(1800|1860|toll[\s-]?free)\b[^.\n]*"
    r"|\bshare (the )?otp only\b[^.\n]*"
    r"|\bshare (the )?otp\b[^.\n]{0,50}\b(only at|at the time of delivery|at (your )?doorstep|only after|only when)\b[^.\n]*"
    r"|\b(your\s+)?(otp|one time password|verification code)\b[^.\n]{0,40}?\bis\s*:?\s*\d{4,8}\b"
    r"|\bi(?:'ll| will| have| had|'ve) (transfer|send|sent|pay|paid|transferred)\b",
    re.IGNORECASE,
)


def check_rules(text: str):
    """Return a list of matched rules: [{"name", "weight", "headline", "reason", "match"}]."""
    cleaned = _SAFE_PHRASES.sub(" ", text)
    hits = []
    for rule, patterns in _COMPILED:
        if any(re.search(u, cleaned, re.IGNORECASE) for u in rule.get("unless", [])):
            continue
        for pat in patterns:
            m = pat.search(cleaned)
            if m:
                hits.append({
                    "name": rule["name"],
                    "weight": rule["weight"],
                    "headline": rule["headline"],
                    "reason": rule["reason"],
                    "match": m.group(0),
                })
                break

    # Messages written in Indian scripts (Tamil, Hindi, Telugu ...)
    found = {h["name"] for h in hits}
    for name in check_indic(text):
        if name in found or name not in _BY_NAME:
            continue
        rule = _BY_NAME[name]
        hits.append({"name": name, "weight": rule["weight"], "headline": rule["headline"],
                     "reason": rule["reason"], "match": "(Indian language)"})
        found.add(name)
    return hits
