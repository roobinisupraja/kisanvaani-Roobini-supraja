"""Authenticated audio upload endpoints with bounded request handling."""

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from python_multipart.exceptions import MultipartParseError
from sqlalchemy.exc import SQLAlchemyError
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile
from starlette.formparsers import MultiPartException, MultiPartParser

from backend.database.assistant_queries import ScopeDenied
from backend.gateway.assistant import answer_question
from backend.voice.audio import VoiceError
from backend.voice.models import Speech, VoiceAnswer

UPLOAD_SCHEMA = {"requestBody": {"required": True, "content": {
    "audio/wav": {"schema": {"type": "string", "format": "binary"}},
    "multipart/form-data": {"schema": {"type": "object", "required": ["file"], "properties": {
        "file": {"type": "string", "format": "binary"}
    }}},
}}}


class UploadLimit(MultiPartException):
    pass


async def read_audio(request: Request, limit: int) -> bytes:
    media_type = request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    multipart = media_type == "multipart/form-data"
    if not multipart and media_type not in {"audio/wav", "audio/x-wav", "audio/wave"}:
        raise VoiceError(415, "unsupported_media", "Send a WAV body or a multipart WAV file.")
    body_limit = limit + 16384 if multipart else limit

    async def bounded():
        received = 0
        async for chunk in request.stream():
            received += len(chunk)
            if received > body_limit:
                raise UploadLimit("Audio upload exceeds the size limit.")
            yield chunk

    try:
        if not multipart:
            return b"".join([chunk async for chunk in bounded()])
        form = await MultiPartParser(request.headers, bounded(), max_files=1, max_fields=0).parse()
        try:
            upload = form.get("file")
            if not isinstance(upload, UploadFile):
                raise VoiceError(422, "missing_audio", "Upload an audio file in the file field.")
            data = await upload.read(limit + 1)
            if len(data) > limit:
                raise UploadLimit("Audio upload exceeds the size limit.")
            return data
        finally:
            await form.close()
    except UploadLimit:
        raise VoiceError(413, "audio_too_large", "Audio exceeds the upload size limit.") from None
    except (MultiPartException, MultipartParseError):
        raise VoiceError(422, "invalid_upload", "Send one WAV file in the file field.") from None


def voice_routes(subject):
    router = APIRouter(prefix="/api/voice", tags=["Voice"])

    async def process(request, verified_subject, language, *, ask=False, playback=True):
        service = request.app.state.service
        voice = request.app.state.voice
        try:
            def preferred_language():
                with service.database.session(verified_subject) as (_, actor):
                    return actor.language

            preferred = await run_in_threadpool(preferred_language)
            voice.check_request(language)
            audio = await read_audio(request, voice.settings.max_bytes)
            if not ask:
                return await run_in_threadpool(voice.recognize, audio, language=language, preferred=preferred)

            def answer(question):
                return answer_question(service, request.app.state.handoff, question, verified_subject)

            return await run_in_threadpool(
                voice.ask, audio, answer, language=language, preferred=preferred, playback=playback
            )
        except VoiceError as exc:
            raise HTTPException(exc.status, {"code": exc.code, "message": str(exc)},
                                headers={"Cache-Control": "no-store"}) from None
        except ScopeDenied:
            raise HTTPException(403, "Authenticated identity is not available") from None
        except SQLAlchemyError:
            raise HTTPException(503, "Assistant data service unavailable") from None

    @router.post("/transcribe", response_model=Speech, openapi_extra=UPLOAD_SCHEMA)
    async def transcribe(request: Request, response: Response, language: str | None = None,
                         verified_subject: str = Depends(subject)):
        response.headers["Cache-Control"] = "no-store"
        return await process(request, verified_subject, language)

    @router.post("/ask", response_model=VoiceAnswer, openapi_extra=UPLOAD_SCHEMA)
    async def ask(request: Request, response: Response, language: str | None = None,
                  playback: bool = True, verified_subject: str = Depends(subject)):
        response.headers["Cache-Control"] = "no-store"
        return await process(request, verified_subject, language, ask=True, playback=playback)

    return router
