"""Select an answer language without translating transcript contents."""

import re
import unicodedata

from backend.orchestrator.intent_classifier import language_of

PROVIDER_LANGUAGES = {"en": "en-IN", "hi": "hi-IN", "mr": "mr-IN", "ta": "ta-IN", "te": "te-IN", "hi-en": "hi-IN"}
SCRIPTS = {"hi": r"[\u0900-\u097f]", "mr": r"[\u0900-\u097f]",
           "ta": r"[\u0b80-\u0bff]", "te": r"[\u0c00-\u0c7f]"}
ENGLISH = re.compile(r"[a-zA-Z]{2,}")


def clean_transcript(value: str) -> str:
    return unicodedata.normalize("NFC", value).strip()


def detected_language(code: str | None):
    code = (code or "").lower()
    if code in PROVIDER_LANGUAGES:
        return code
    if code in {"en-us", "en-gb"}:
        return "en"
    return next((key for key, value in PROVIDER_LANGUAGES.items() if value.lower() == code), None)


def code_mix(text: str, language: str, preferred: str):
    # Code-mix output can contain an Indic script even when English predominates.
    if language == "en" and ENGLISH.search(text) and any(
        re.search(pattern, text) for pattern in set(SCRIPTS.values())
    ):
        language = language_of(text, preferred)
    romanized = language in {"en", "hi", "hi-en"} and language_of(text, "hi") == "hi-en"
    mixed_script = language in SCRIPTS and bool(ENGLISH.search(text) and re.search(SCRIPTS[language], text))
    if romanized or mixed_script and language == "hi":
        return "hi-en", True
    return language, mixed_script
