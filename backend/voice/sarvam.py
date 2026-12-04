"""Sarvam's documented multipart STT and JSON TTS REST adapters."""

import base64
import binascii

import httpx

from backend.voice.audio import Audio, VoiceError
from backend.voice.providers import Transcription

_BASE = "https://api.sarvam.ai"


def _post(client, endpoint, key, **kwargs):
    try:
        response = client.post(_BASE + endpoint, headers={"api-subscription-key": key}, **kwargs)
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, dict):
            raise ValueError
        return payload
    except (httpx.HTTPError, ValueError) as exc:
        status = exc.response.status_code if isinstance(exc, httpx.HTTPStatusError) else None
        if status in {401, 403}:
            raise VoiceError(503, "voice_provider_configuration", "Voice provider credentials are unavailable or invalid.") from None
        if status == 429:
            raise VoiceError(503, "voice_provider_busy", "Voice is busy. Try again or use text.") from None
        if isinstance(exc, httpx.TimeoutException):
            raise VoiceError(504, "voice_provider_timeout", "Voice timed out. Try again or use text.") from None
        raise VoiceError(502, "voice_provider_error", "The voice provider could not complete the request.") from None


class SarvamSTT:
    def __init__(self, client: httpx.Client, key: str, model: str, mode: str):
        self.client, self.key, self.model, self.mode = client, key, model, mode

    def transcribe(self, audio: Audio) -> Transcription:
        payload = _post(
            self.client, "/speech-to-text", self.key,
            files={"file": ("recording.wav", audio.data, "audio/wav")},
            data={"model": self.model, "mode": self.mode, "language_code": "unknown"},
        )
        text = payload.get("transcript")
        language = payload.get("language_code")
        probability = payload.get("language_probability")
        if (not isinstance(text, str) or language is not None and not isinstance(language, str)
                or probability is not None and (type(probability) not in {float, int} or not 0 <= probability <= 1)):
            raise VoiceError(502, "invalid_transcription", "The voice provider returned an invalid transcript.")
        return Transcription(text=text, language_code=language, language_probability=probability)


class SarvamTTS:
    def __init__(self, client: httpx.Client, key: str, model: str, speaker: str | None):
        self.client, self.key, self.model, self.speaker = client, key, model, speaker

    def synthesize(self, text: str, language_code: str) -> bytes:
        if not 1 <= len(text) <= 2500:
            raise VoiceError(422, "tts_text_length", "The approved response is too long for voice playback.")
        data = {"text": text, "language_code": language_code, "model": self.model,
                "output_audio_codec": "wav", "speech_sample_rate": 16000}
        if self.speaker:
            data["speaker"] = self.speaker
        payload = _post(self.client, "/text-to-speech", self.key, json=data)
        audio = payload.get("audios")
        if isinstance(audio, list) and len(audio) == 1 and isinstance(audio[0], str) and len(audio[0]) <= 8 * 1024 * 1024:
            try:
                return base64.b64decode(audio[0], validate=True)
            except (binascii.Error, ValueError):
                pass
        raise VoiceError(502, "invalid_synthesis", "The voice provider returned invalid audio.")
