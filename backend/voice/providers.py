"""Interfaces for speech recognition and answer synthesis."""

from dataclasses import dataclass
from typing import Protocol

from backend.voice.audio import Audio


@dataclass(frozen=True)
class Transcription:
    text: str
    language_code: str | None
    language_probability: float | None = None
    speech_confidence: float | None = None


class STTProvider(Protocol):
    def transcribe(self, audio: Audio) -> Transcription: ...


class TTSProvider(Protocol):
    def synthesize(self, text: str, language_code: str) -> bytes: ...
