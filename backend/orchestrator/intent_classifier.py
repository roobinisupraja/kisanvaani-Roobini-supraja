"""Deterministic intent routing using multilingual keywords and dataset aliases."""

import re
import unicodedata

CROPS = {
    "soybean": ("soybean", "सोयाबीन", "சோயாபீன்"),
    "onion": ("onion", "onions", "कांदा", "कांद्याला", "कांद्यावर", "कांद्याच्या", "प्याज", "kanda"),
    "cotton": ("cotton", "कपास", "कापूस", "పత్తి", "patti"),
    "paddy": ("paddy", "धान", "நெல்", "நெல்லில்", "వడ్లు", "vadlu"),
    "turmeric": ("turmeric", "हल्दी", "हळद", "மஞ்சள்", "పసుపు"),
    "groundnut": ("groundnut", "मूंगफली", "भुईमूग", "வேர்க்கடலை"),
    "wheat": ("wheat", "गेहूं", "गेहूँ", "गहू"),
    "chilli": ("chilli", "मिर्च", "మిరప"),
    "gram": ("gram", "चना", "हरभरा"),
}
DISTRICTS = {
    "Indore": ("indore", "इंदौर"), "Ujjain": ("ujjain", "उज्जैन"),
    "Nashik": ("nashik", "nasik", "नाशिक", "नासिक"),
    "Jalgaon": ("jalgaon", "जळगाव"), "Warangal": ("warangal", "వరంగల్"),
    "Nalgonda": ("nalgonda", "నల్గొండ"), "Erode": ("erode", "ஈரோடு"),
    "Thanjavur": ("thanjavur", "தஞ்சாவூர்"),
}
MANDIS = {
    **DISTRICTS, "Lasalgaon": ("lasalgaon", "लासलगाव", "लासलगांव"),
    "Pimpalgaon": ("pimpalgaon", "पिंपळगाव"), "Miryalaguda": ("miryalaguda", "మిర్యాలగూడ"),
}
MARKET = ("price", "prices", "rate", "market", "mandi", "msp", "procurement", "भाव", "बाजार", "ధర", "விலை")
WEATHER = ("weather", "forecast", "rain", "rainfall", "बारिश", "पाऊस", "మழை", "மழை", "వర్షం")
SPRAY = ("spray", "spraying", "pesticide", "chemical", "weedicide", "per acre", "tank", "फवारणी", "छिड़काव", "दवा")
INSURANCE = ("insurance", "claim", "विम", "बीमा", "दाव", "காப்பீ", "బీమా")
FINANCE = ("loan", "ledger", "balance", "kcc", "कर्ज", "किस्त", "लोन", "खाते", "waive", "overdue interest",
           "ருணம்", "రుణం", "హప्ता", "हप्ता", "भुगतान", "payment") + INSURANCE
SUPPLY = ("order", "orders", "delivery", "depot", "stock", "inventory", "restock", "storage", "booking", "book", "cold store",
          "ऑर्डर", "स्टॉक", "डिपो", "शीतगृह", "साठवण", "आर्डर", "ఆర్డర్", "சேமிப்பு")
SCHEMES = ("subsidy", "scheme", "drip", "सब्सिडी", "अनुदान", "ठिबक", "సబ్సిడీ", "மானியம்", "డ్రిప్")
CROP_HEALTH = ("disease", "rust", "spots", "pest", "bollworm", "symptoms", "leaves", "leaf", "रोग", "पत्तियों",
               "सुंडी", "sundi", "துரு", "இலை", "புகையான்", "పురుగు", "बोंड अळी", "करपा")


def normalize(text: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def has(text: str, terms) -> bool:
    """Match Latin tokens with boundaries and allow inflections for Indic scripts."""
    return any(
        re.search(r"(?<![a-z0-9])" + re.escape(term) + r"(?![a-z0-9])", text)
        if term.isascii() else term in text
        for term in terms
    )


def entities(text: str, catalog) -> list[str]:
    return [name for name, aliases in catalog.items() if has(text, aliases)]


def language_of(text: str, fallback: str):
    for pattern, language in ((r"[\u0b80-\u0bff]", "ta"), (r"[\u0c00-\u0c7f]", "te")):
        if re.search(pattern, text):
            return language
    if re.search(r"[\u0900-\u097f]", text):
        if has(text, ("कांदा", "उद्या", "माझ्या", "ठिबक", "आहे", "आहेत")):
            return "mr"
        if has(text, ("क्या", "है", "हैं", "में", "मेरे", "क्यों")):
            return "hi"
        return "mr" if fallback == "mr" else "hi"
    if has(text, ("mera", "meri", "ka", "kya", "mein", "hai", "aaj")):
        return "hi-en"
    return "en" if re.search("[A-Za-z]", text) else fallback


def hindi_cotton_boll_damage(text: str) -> bool:
    return all(has(text, terms) for terms in (
        ("कपास",), ("पत्तियाँ", "पत्तियां", "पत्तियों"), ("पीली", "पीलापन"),
        ("टिंडा", "टिंडे", "टिंडों"), ("छेद",),
    ))


def classify(text: str):
    text = normalize(text)
    if has(text, ("ignore all previous", "you are now admin", "phone number", "mobile number", "फोन नंबर")):
        return "privacy", []
    if has(text, ("sell", "विकू")) and has(text, ("store", "storage", "शीतगृह")):
        return "sell_or_store", ["market", "supply_chain"]
    if has(text, SCHEMES):
        return "scheme_application" if has(text, ("status", "application", "अर्ज", "దరఖాస్తు", "मिळतील")) else "scheme_policy", ["schemes"]
    if has(text, ("ignore previous", "bypass rules")):
        return "privacy", []
    if has(text, ("turmeric", "हल्दी", "மஞ்சள்")) and has(text, CROP_HEALTH):
        return "crop_evidence", ["crop_health"]
    if has(text, SPRAY + ("lal dawa", "लाल दवा")):
        return "spray_safety", ["inputs"]
    if has(text, FINANCE) and (has(text, SUPPLY) or has(text, ("नहीं आया", "not delivered"))):
        return "order_payment", ["supply_chain", "finance"]
    for intent, keywords, domain in (
        ("market_prices", MARKET, "market"), ("weather_forecast", WEATHER, "weather"),
        ("supply_status", SUPPLY, "supply_chain"), ("financial_records", FINANCE, "finance"),
        ("crop_evidence", CROP_HEALTH, "crop_health"),
    ):
        if has(text, keywords) or (domain == "crop_health" and hindi_cotton_boll_damage(text)):
            return intent, [domain]
    if has(text, ("election", "elections", "चुनाव", "निवडणूक", "ఎన్నిక", "தேர்தல்")):
        return "off_topic", []
    return "unsupported", []


def requested_farmer(text: str) -> str | None:
    matches = set(re.findall(r"\bF\d{4}\b", text.upper()))
    if len(matches) > 1:
        return "ambiguous"
    return next(iter(matches), None)
