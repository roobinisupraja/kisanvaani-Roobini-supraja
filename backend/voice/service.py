"""Orchestrate recognition, the existing safe assistant, and playback."""

import base64
import os
from collections.abc import Callable
from collections import Counter
from contextlib import contextmanager
from dataclasses import dataclass
from time import monotonic

import httpx

from backend.orchestrator.intent_classifier import language_of
from backend.orchestrator.state import Answer, Question
from backend.voice.audio import Audio, VoiceError, split_wav, validate_wav
from backend.voice.language import PROVIDER_LANGUAGES, clean_transcript, code_mix, detected_language
from backend.voice.models import Playback, Speech, VoiceAnswer
from backend.voice.providers import STTProvider, TTSProvider, Transcription
from backend.voice.sarvam import SarvamSTT, SarvamTTS

REPEAT = {
    "en": "Please repeat your question clearly.",
    "hi": "कृपया अपना सवाल साफ़ बोलकर दोहराएँ।",
    "mr": "कृपया तुमचा प्रश्न स्पष्टपणे पुन्हा बोला.",
    "ta": "உங்கள் கேள்வியைத் தெளிவாக மீண்டும் சொல்லுங்கள்.",
    "te": "దయచేసి మీ ప్రశ్నను స్పష్టంగా మళ్లీ చెప్పండి.",
}
LANGUAGE = {
    "en": "Please repeat in a supported language.",
    "hi": "कृपया समर्थित भाषा में फिर से बोलें।",
    "mr": "कृपया समर्थित भाषेत पुन्हा बोला.",
    "ta": "ஆதரிக்கப்படும் மொழியில் மீண்டும் சொல்லுங்கள்.",
    "te": "మద్దతు ఉన్న భాషలో దయచేసి మళ్లీ చెప్పండి.",
}
LONG_TRANSCRIPT = {
    "en": "Your full transcript is below. Send shorter questions of up to 1,500 characters for an answer.",
    "hi": "आपकी पूरी बात नीचे लिखी है। जवाब पाने के लिए 1,500 अक्षरों तक के छोटे सवाल भेजें।",
    "mr": "तुमचे पूर्ण बोलणे खाली दिले आहे. उत्तरासाठी 1,500 अक्षरांपर्यंतचे छोटे प्रश्न पाठवा.",
    "ta": "முழு உரை கீழே உள்ளது. பதில் பெற 1,500 எழுத்துகளுக்குள் சிறிய கேள்விகளை அனுப்புங்கள்.",
    "te": "పూర్తి లిప్యంతరీకరణ కింద ఉంది. సమాధానం కోసం 1,500 అక్షరాల్లోపు చిన్న ప్రశ్నలు పంపండి.",
}


@dataclass(frozen=True)
class VoiceSettings:
    languages: frozenset[str] = frozenset(PROVIDER_LANGUAGES)
    max_bytes: int = 3 * 1024 * 1024
    max_seconds: float = 29.0
    min_language_probability: float = 0.65
    min_speech_confidence: float = 0.60

    def __post_init__(self):
        if not self.languages or not self.languages <= PROVIDER_LANGUAGES.keys():
            raise ValueError("VOICE_LANGUAGES must list supported languages")
        if not 1024 <= self.max_bytes <= 8 * 1024 * 1024 or not 1 <= self.max_seconds < 30:
            raise ValueError("Voice requires a 1 KiB–8 MiB upload limit and a Sarvam chunk length of 1 to under 30 seconds")
        if not all(0 <= value <= 1 for value in (self.min_language_probability, self.min_speech_confidence)):
            raise ValueError("Voice confidence thresholds must be between 0 and 1")

    @classmethod
    def from_environment(cls):
        return cls(
            languages=frozenset(item.strip() for item in os.getenv(
                "VOICE_LANGUAGES", ",".join(PROVIDER_LANGUAGES)
            ).split(",")),
            max_bytes=int(os.getenv("VOICE_MAX_UPLOAD_BYTES", str(cls.max_bytes))),
            max_seconds=float(os.getenv("VOICE_MAX_DURATION_SECONDS", str(cls.max_seconds))),
            min_language_probability=float(os.getenv("VOICE_MIN_LANGUAGE_PROBABILITY", "0.65")),
            min_speech_confidence=float(os.getenv("VOICE_MIN_SPEECH_CONFIDENCE", "0.60")),
        )


class VoiceService:
    def __init__(self, stt: STTProvider | None, tts: TTSProvider | None, settings: VoiceSettings):
        self.stt = stt
        self.tts = tts
        self.settings = settings

    def check_request(self, language: str | None):
        if self.stt is None:
            raise VoiceError(503, "voice_provider_configuration", "Speech recognition is not configured. Use text.")
        if language is not None and language not in self.settings.languages:
            raise VoiceError(422, "unsupported_language", "Choose a configured answer language.")

    def transcribe(self, audio: Audio) -> Transcription:
        if audio.duration <= self.settings.max_seconds:
            return self.stt.transcribe(audio)
        deadline = monotonic() + 75
        parts = []
        for chunk in split_wav(audio, self.settings.max_seconds):
            if monotonic() >= deadline:
                raise VoiceError(504, "voice_provider_timeout", "Transcribing this recording took too long. Try sending it in shorter parts.")
            part = self.stt.transcribe(chunk)
            if clean_transcript(part.text):
                parts.append(part)
        language_weights = Counter()
        for part in parts:
            language_weights[detected_language(part.language_code)] += len(clean_transcript(part.text))
        return Transcription(
            text=" ".join(clean_transcript(part.text) for part in parts),
            language_code=max(language_weights, key=language_weights.get) if language_weights else None,
            language_probability=min((part.language_probability for part in parts
                                      if part.language_probability is not None), default=None),
            speech_confidence=min((part.speech_confidence for part in parts
                                   if part.speech_confidence is not None), default=None),
        )

    def recognize(self, data: bytes, *, language: str | None = None, preferred: str = "en"):
        self.check_request(language)
        audio = validate_wav(data, self.settings.max_bytes)
        result = self.transcribe(audio)
        transcript = clean_transcript(result.text)
        detected = detected_language(result.language_code)
        reply = language or (detected if detected in self.settings.languages else None) or preferred
        locale = "hi" if reply == "hi-en" else reply
        scores = {"language_probability": result.language_probability, "speech_confidence": result.speech_confidence}

        if (not any(char.isalnum() for char in transcript)
                or result.speech_confidence is not None
                and not self.settings.min_speech_confidence <= result.speech_confidence <= 1):
            return Speech(status="repeat", transcript=transcript, language=reply,
                          message=REPEAT.get(locale, REPEAT["en"]), **scores)
        if (detected not in self.settings.languages
                or result.language_probability is not None
                and not self.settings.min_language_probability <= result.language_probability <= 1):
            return Speech(status="clarify_language", transcript=transcript, language=reply,
                          message=LANGUAGE.get(locale, LANGUAGE["en"]), **scores)
        script_language = language_of(transcript.casefold(), detected)
        if detected == "en" and script_language in {"hi", "mr", "ta", "te"}:
            detected = script_language
        detected, mixed = code_mix(transcript, detected, language or preferred)
        if detected == "hi-en" and detected not in self.settings.languages:
            detected = "hi"
        if detected not in self.settings.languages:
            return Speech(status="clarify_language", transcript=transcript, language=reply,
                          message=LANGUAGE.get(locale, LANGUAGE["en"]), **scores)
        return Speech(status="recognized", transcript=transcript, language=detected, code_mixed=mixed, **scores)

    def ask(self, data: bytes, answer: Callable[[Question], Answer], *, language=None, preferred="en", playback=True):
        speech = self.recognize(data, language=language, preferred=preferred)
        if speech.status != "recognized":
            return VoiceAnswer(speech=speech)
        if len(speech.transcript) > 1500:
            reply = language or speech.language
            return VoiceAnswer(speech=speech.model_copy(update={
                "message": LONG_TRANSCRIPT.get("hi" if reply == "hi-en" else reply, LONG_TRANSCRIPT["en"]),
            }))
        response = answer(Question(text=speech.transcript, language=language or speech.language))
        result = VoiceAnswer(speech=speech, assistant=response)
        if not playback:
            return result
        if self.tts is None:
            return result.model_copy(update={"audio_status": "unavailable", "audio_error": "voice_provider_configuration"})
        spoken = response.answer
        if response.escalation and response.escalation.ticket_id and response.escalation.message:
            spoken += " " + response.escalation.message
        try:
            raw = self.tts.synthesize(spoken, PROVIDER_LANGUAGES[response.language])
            validate_wav(raw, 6 * 1024 * 1024, 180)
        except VoiceError as exc:
            return result.model_copy(update={"audio_status": "unavailable", "audio_error": exc.code})
        playback = Playback(data=base64.b64encode(raw).decode("ascii"))
        return result.model_copy(update={"audio_status": "ready", "audio": playback})


@contextmanager
def configured_voice():
    """Build configured adapters without a startup dependency on provider credentials."""
    settings = VoiceSettings.from_environment()
    stt_name = os.getenv("VOICE_STT_PROVIDER", "sarvam")
    tts_name = os.getenv("VOICE_TTS_PROVIDER", "sarvam")
    if stt_name not in {"sarvam", "disabled"} or tts_name not in {"sarvam", "disabled"}:
        raise ValueError("Unknown voice provider")
    key = os.getenv("SARVAM_API_KEY", "").strip()
    with httpx.Client(timeout=httpx.Timeout(25, connect=5)) as client:
        stt = SarvamSTT(client, key, os.getenv("SARVAM_STT_MODEL", "saaras:v4"),
                        os.getenv("SARVAM_STT_MODE", "codemix")) if key and stt_name == "sarvam" else None
        tts = SarvamTTS(client, key, os.getenv("SARVAM_TTS_MODEL", "bulbul:v3"),
                        os.getenv("SARVAM_TTS_SPEAKER") or None) if key and tts_name == "sarvam" else None
        yield VoiceService(stt, tts, settings)
