"""Authenticated audio upload endpoints with bounded request handling."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy.exc import SQLAlchemyError
from starlette.concurrency import run_in_threadpool

from backend.database.assistant_queries import ScopeDenied
from backend.gateway.assistant import answer_question
from backend.gateway.uploads import UploadError, read_upload
from backend.images.errors import ImageError
from backend.images.routes import image_http_error
from backend.voice.audio import VoiceError
from backend.voice.models import Speech, VoiceAnswer

UPLOAD_SCHEMA = {"requestBody": {"required": True, "content": {
    "audio/wav": {"schema": {"type": "string", "format": "binary"}},
    "multipart/form-data": {"schema": {"type": "object", "required": ["file"], "properties": {
        "file": {"type": "string", "format": "binary"}
    }}},
}}}


async def read_audio(request: Request, limit: int):
    try:
        return await read_upload(request, limit, {"audio/wav", "audio/x-wav", "audio/wave"})
    except UploadError as exc:
        if exc.status == 413:
            raise VoiceError(413, "audio_too_large", "Audio exceeds the upload size limit.") from None
        if exc.status == 415:
            raise VoiceError(415, "unsupported_media", "Send a WAV body or a multipart WAV file.") from None
        code = "missing_audio" if exc.code == "missing_upload" else "invalid_upload"
        raise VoiceError(422, code, "Send one WAV file in the file field.") from None


def voice_routes(subject, *, public=False):
    prefix = "/api/public/voice" if public else "/api/voice"
    router = APIRouter(prefix=prefix, tags=["Voice"])

    async def process(request, verified_subject, language, *, ask=False, playback=True, image_id=None):
        service = request.app.state.service
        voice = request.app.state.voice
        try:
            def preferred_language():
                with service.database.session(verified_subject) as (_, actor):
                    return actor.language

            preferred = "en" if public else await run_in_threadpool(preferred_language)
            images = request.app.state.guest_images if public else request.app.state.images
            handoff = None if public else request.app.state.handoff
            if image_id is not None:
                await run_in_threadpool(images.get, verified_subject, image_id)
            voice.check_request(language)
            audio = await read_audio(request, voice.settings.max_bytes)
            if not ask:
                return await run_in_threadpool(voice.recognize, audio, language=language, preferred=preferred)

            def answer(question):
                question = question.model_copy(update={"image_id": image_id})
                return answer_question(service, handoff, question, verified_subject, images=images)

            return await run_in_threadpool(
                voice.ask, audio, answer, language=language, preferred=preferred, playback=playback
            )
        except ImageError as exc:
            raise image_http_error(exc) from None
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

    @router.get("/limits")
    async def limits(request: Request, response: Response, verified_subject: str = Depends(subject)):
        response.headers["Cache-Control"] = "no-store"
        return {"max_upload_bytes": request.app.state.voice.settings.max_bytes}

    @router.post("/ask", response_model=VoiceAnswer, openapi_extra=UPLOAD_SCHEMA)
    async def ask(request: Request, response: Response, language: str | None = None,
                  playback: bool = True, image_id: UUID | None = None, verified_subject: str = Depends(subject)):
        response.headers["Cache-Control"] = "no-store"
        return await process(request, verified_subject, language, ask=True, playback=playback, image_id=image_id)

    return router
