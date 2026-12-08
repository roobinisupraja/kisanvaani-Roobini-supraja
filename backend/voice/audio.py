"""Bounded WAV validation for uploads and playback."""

import io
import struct
import wave
from dataclasses import dataclass
from math import ceil


class VoiceError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status = status
        self.code = code


@dataclass(frozen=True)
class Audio:
    data: bytes
    duration: float


def validate_wav(data: bytes, max_bytes: int, max_seconds: float | None = None) -> Audio:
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
            if max_seconds is not None and duration > max_seconds:
                raise VoiceError(413, "audio_too_long", "The recording exceeds the duration limit.")
            if frames == 0 or len(wav.readframes(frames)) != frames * wav.getnchannels() * 2:
                raise VoiceError(422, "invalid_audio", "The WAV recording is empty or truncated.")
    except (wave.Error, EOFError, struct.error):
        raise VoiceError(422, "invalid_audio", "The WAV recording could not be read.") from None
    return Audio(data, duration)


def split_wav(audio: Audio, max_seconds: float):
    """Yield complete PCM WAVs in recording order, with no dropped frames."""
    if audio.duration <= max_seconds:
        yield audio
        return
    with wave.open(io.BytesIO(audio.data), "rb") as source:
        rate = source.getframerate()
        remaining = source.getnframes()
        count = ceil(remaining / int(max_seconds * rate))
        if count > 32:
            raise VoiceError(413, "audio_too_long", "This recording needs too many transcription requests. Send it in shorter parts.")
        for chunks_left in range(count, 0, -1):
            frames = ceil(remaining / chunks_left)
            output = io.BytesIO()
            with wave.open(output, "wb") as target:
                target.setnchannels(source.getnchannels())
                target.setsampwidth(source.getsampwidth())
                target.setframerate(rate)
                target.writeframes(source.readframes(frames))
            remaining -= frames
            yield Audio(output.getvalue(), frames / rate)
