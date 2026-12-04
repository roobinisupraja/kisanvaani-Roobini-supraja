"""Voice API response contracts."""

from typing import Literal

from pydantic import BaseModel

from backend.orchestrator.state import Answer, Language


class Speech(BaseModel):
    transcript: str
    status: Literal["recognized", "repeat", "clarify_language"]
    language: Language | None = None
    code_mixed: bool = False
    language_probability: float | None = None
    speech_confidence: float | None = None
    message: str | None = None


class Playback(BaseModel):
    media_type: Literal["audio/wav"] = "audio/wav"
    encoding: Literal["base64"] = "base64"
    data: str


class VoiceAnswer(BaseModel):
    speech: Speech
    assistant: Answer | None = None
    audio: Playback | None = None
    audio_status: Literal["ready", "unavailable", "not_requested"] = "not_requested"
    audio_error: str | None = None
