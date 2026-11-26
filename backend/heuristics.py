"""Instant, offline scam-signal detector.

Why this exists
---------------
A Gemini call takes ~1-3 seconds. Scams work in seconds too, so Kavach shows an
*instant* "something looks off" signal from these rules, and Gemini then confirms or
overrules it with real reasoning.

It is also the safety net: if Gemini is unreachable (bad Wi-Fi, quota), the app keeps
protecting the user in a clearly-labelled "offline mode" instead of going silent.

Rules cover English, Hindi (Devanagari) and Hinglish (Hindi in Roman letters).
Each rule has a weight and the playbooks it points to.
"""
import re
from dataclasses import dataclass

# (id, regex, weight, human label, playbook ids)
_RULES: list[tuple[str, str, int, str, tuple[str, ...]]] = [
    (
        "digital_arrest",
        r"digital\s*arrest|डिजिटल\s*अरेस्ट|डिजिटल\s*गिरफ्त|video\s*call.{0,40}(arrest|custody)|house\s*arrest",
        60,
        "Mentions 'digital arrest' (this does not exist in Indian law)",
        ("digital_arrest",),
    ),
    (
        "authority_threat",
        r"(cbi|ed\b|narcotics|ncb|customs|cyber\s*crime|police|trai|supreme\s*court|इंस्पेक्टर|सीबीआई|पुलिस|कस्टम|साइबर\s*क्राइम|ट्राई).{0,80}"
        r"(arrest|warrant|case|fir|custody|seize|गिरफ्तार|वारंट|केस|मुकदमा|एफआईआर|girftar)",
        35,
        "Caller claims to be an officer and threatens arrest or a case",
        ("digital_arrest", "courier_customs"),
    ),
    (
        "secrecy",
        r"(don'?t|do\s*not|mat|नहीं|मत)\s*(tell|inform|share|bata|बताना|बताइए|बताएं|बोलना).{0,30}(anyone|family|kisi|किसी|घर)|"
        r"किसी\s*को\s*(भी\s*)?(मत|नहीं)\s*बता|kisi\s*ko\s*(bhi\s*)?(mat|nahi)\s*bata|stay\s*on\s*(the\s*)?(line|call|video)|"
        r"लाइन\s*पर\s*रह|call\s*(cut|disconnect)\s*(mat|na)\s*kar|फोन\s*मत\s*काट|keep\s*this\s*(confidential|secret)|गोपनीय",
        40,
        "Caller demands secrecy or says not to hang up",
        ("digital_arrest",),
    ),
    (
        "safe_account",
        r"safe\s*account|secure\s*account|verification\s*account|rbi\s*account|सुरक्षित\s*खात|सेफ\s*अकाउंट|"
        r"(transfer|ट्रांसफर|भेज).{0,50}(verification|verify|जांच|सत्यापन|investigation)",
        55,
        "Asks you to move money to a 'safe' or 'verification' account",
        ("digital_arrest", "fake_kyc"),
    ),
    (
        "otp_pin",
        r"\botp\b|ओटीपी|\bcvv\b|\bpin\b.{0,20}(share|bata|batao|बता|बताओ|बताइए|daal|dal[oi]|enter)|enter\s*(your\s*)?(upi\s*)?pin|upi\s*pin\s*(daal|dal)|card\s*number|कार्ड\s*नंबर",
        30,
        "Asks for OTP, PIN or card details",
        ("fake_kyc", "upi_collect"),
    ),
    (
        "remote_app",
        r"any\s*desk|team\s*viewer|quick\s*support|rustdesk|screen\s*shar|एनीडेस्क|स्क्रीन\s*शेयर|remote\s*(access|app)",
        60,
        "Asks you to install a screen-sharing / remote-access app",
        ("fake_kyc", "remote_access"),
    ),
    (
        "arrest_threat",
        r"\bwarrant\b|वारंट|गिरफ्तार|girftar|(will|be)\s*arrested|arrest\s*(you|karenge|kar)",
        35,
        "Threatens arrest or a warrant",
        ("digital_arrest",),
    ),
    (
        "advance_fee",
        r"(processing|clearance|registration|release|verification)\s*(fee|charge)|fee.{0,30}(release|unlock|prize)",
        35,
        "Demands a fee before you can get a prize / refund / clearance",
        ("advance_fee", "courier_customs"),
    ),
    (
        "blackmail",
        r"(send|bhej|share).{0,40}(photos?|pictures?|videos?).{0,40}(contacts?|family|relatives)|(morph|viral).{0,30}(photo|video)",
        45,
        "Threatens to send your photos or shame you to your contacts",
        ("loan_app",),
    ),
    (
        "parcel_drugs",
        r"parcel|courier|fedex|dhl|blue\s*dart|पार्सल|कूरियर|drugs?|ड्रग|narcotic|passport.{0,30}(found|mil)|aadhaar.{0,40}(misuse|illegal|link)|आधार.{0,40}(गलत|अवैध)",
        25,
        "Mentions a parcel with drugs / illegal items linked to your ID",
        ("courier_customs", "digital_arrest"),
    ),
    (
        "kyc_block",
        r"kyc|account.{0,30}(block|suspend|freeze|close)|खाता.{0,20}(बंद|ब्लॉक|फ्रीज)|sim.{0,20}(block|band)|सिम.{0,20}बंद|"
        r"electricity.{0,30}(cut|disconnect)|बिजली.{0,20}(कट|कटेगा)",
        30,
        "Threatens to block your account / SIM / electricity unless you act now",
        ("fake_kyc", "electricity_bill"),
    ),
    (
        "money_ask",
        r"(pay|transfer|send|deposit|जमा|ट्रांसफर|भेज[ोि]?|भेजना|bhej[oi]?).{0,40}(fee|charge|fine|penalty|amount|rs\.?|₹|rupee|रुपये|जुर्माना|शुल्क|\d{3,})|(\d[\d,]{2,}|rs\.?|₹).{0,25}(transfer|bhej|ट्रांसफर|भेज)",
        25,
        "Asks you to send money right now",
        ("digital_arrest", "fake_kyc", "advance_fee"),
    ),
    (
        "collect_request",
        r"collect\s*request|accept\s*(the\s*)?request|accept\s*(kar|kij)|approve\s*(the\s*)?(request|payment)|scan\s*(this|the)\s*qr|"
        r"request\s*accept\s*kar|approve\s*kar|क्यूआर.{0,10}स्कैन|रिक्वेस्ट\s*(एक्सेप्ट|स्वीकार)|refund.{0,40}(pin|scan|accept)",
        40,
        "Says you must accept a request / scan a QR / enter PIN to RECEIVE money (you never do)",
        ("upi_collect",),
    ),
    (
        "prize_refund",
        r"lottery|lucky\s*draw|prize|you\s*(have\s*)?won|cashback.{0,20}(claim|pending)|लॉटरी|इनाम|जीत[ाे]|kbc",
        30,
        "Promises a prize / lottery / cashback you must 'claim'",
        ("advance_fee", "upi_collect"),
    ),
    (
        "investment_task",
        r"guaranteed\s*(return|profit)|double\s*(your\s*)?money|work\s*from\s*home|part[\s-]*time.{0,20}(job|task)|"
        r"like\s*(and\s*)?(subscribe|youtube)|telegram\s*group|crypto\s*(trading|invest)|दोगुना|घर\s*बैठे\s*कमाएं|टास्क",
        30,
        "Offers guaranteed returns or easy task-based earnings",
        ("investment_task",),
    ),
    (
        "loan_app",
        r"instant\s*loan|loan\s*app|loan.{0,30}(photos?|contacts?|gallery)|लोन\s*ऐप|कॉन्टैक्ट.{0,20}भेज",
        30,
        "Instant-loan pressure involving your contacts or photos",
        ("loan_app",),
    ),
    (
        "urgency",
        r"\b(urgent(ly)?|immediately|right\s*now|within\s*\d+\s*(min|hour)|last\s*warning|abhi|turant|jaldi)\b|तुरंत|अभी\s*के\s*अभी|जल्दी|फौरन|आधे\s*घंटे|एक\s*घंटे\s*में",
        12,
        "Creates artificial urgency",
        (),
    ),
]
_COMPILED = [(i, re.compile(p, re.IGNORECASE | re.DOTALL), w, label, pb) for i, p, w, label, pb in _RULES]


@dataclass
class HeuristicResult:
    score: int
    flags: list[dict]  # [{id, label, match}]
    playbook_ids: list[str]

    @property
    def level(self) -> str:
        return "danger" if self.score >= 70 else "caution" if self.score >= 30 else "safe"


def scan(text: str) -> HeuristicResult:
    """Run every rule on `text`. Weights add up (capped at 100)."""
    flags: list[dict] = []
    total = 0
    playbooks: dict[str, int] = {}
    for rule_id, rx, weight, label, pbs in _COMPILED:
        m = rx.search(text or "")
        if not m:
            continue
        total += weight
        flags.append({"id": rule_id, "label": label, "match": m.group(0)[:80]})
        for pb in pbs:
            playbooks[pb] = playbooks.get(pb, 0) + weight
    ranked = sorted(playbooks, key=lambda k: -playbooks[k])
    return HeuristicResult(score=min(100, total), flags=flags, playbook_ids=ranked)


# Spoken warnings used ONLY in offline/degraded mode when Gemini is unavailable.
OFFLINE_INTERVENTIONS = {
    "hi": "रुकिए! यह धोखाधड़ी लग रही है। कोई भी सरकारी एजेंसी वीडियो कॉल पर गिरफ्तार नहीं करती। पैसे या ओटीपी न दें, फोन काटिए और 1930 पर कॉल कीजिए।",
    "en": "Stop. This looks like a scam. No agency arrests anyone over a call. Do not send money or share any OTP. Hang up and call 1930.",
}


def offline_intervention(language: str) -> str:
    return OFFLINE_INTERVENTIONS.get((language or "en").split("-")[0].lower(), OFFLINE_INTERVENTIONS["en"])
