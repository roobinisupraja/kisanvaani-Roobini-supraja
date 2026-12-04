"""Bounded WAV validation for uploads and playback."""

import io
import struct
import wave
from dataclasses import dataclass


class VoiceError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status = status
        self.code = code


@dataclass(frozen=True)
class Audio:
    data: bytes
    duration: float


def validate_wav(data: bytes, max_bytes: int, max_seconds: float) -> Audio:
    """Verify the container, PCM parameters, and actual frame count."""
    if len(data) > max_bytes:
        raise VoiceError(413, "audio_too_large", "Audio exceeds the upload size limit.")
    if len(data) < 12 or data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        raise VoiceError(415, "unsupported_audio", "Upload a 16-bit PCM WAV recording.")
    if int.from_bytes(data[4:8], "little") + 8 != len(data):
        raise VoiceError(422, "invalid_audio", "The WAV length does not match its header.")
    try:
        with wave.open(io.BytesIO(data), "rb") as wav:
            if wav.getsampwidth() != 2 or wav.getnchannels() not in {1, 2} or not 8000 <= wav.getframerate() <= 48000:
                raise VoiceError(415, "unsupported_audio", "Use 16-bit mono or stereo PCM WAV at 8–48 kHz.")
            frames = wav.getnframes()
            duration = frames / wav.getframerate()
            if duration > max_seconds:
                raise VoiceError(413, "audio_too_long", "The recording exceeds the duration limit.")
            if frames == 0 or len(wav.readframes(frames)) != frames * wav.getnchannels() * 2:
                raise VoiceError(422, "invalid_audio", "The WAV recording is empty or truncated.")
    except (wave.Error, EOFError, struct.error):
        raise VoiceError(422, "invalid_audio", "The WAV recording could not be read.") from None
    return Audio(data, duration)
