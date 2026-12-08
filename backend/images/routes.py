"""Authenticated crop image upload, quality and analysis APIs."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy.exc import SQLAlchemyError
from starlette.concurrency import run_in_threadpool

from backend.database.assistant_queries import ScopeDenied
from backend.gateway.assistant import analyze_question
from backend.gateway.uploads import UploadError, read_upload
from backend.images.errors import ImageError
from backend.images.models import AnalyzeRequest, ImageReceipt, RecordedAnalysis
from backend.orchestrator.state import Question

BINARY = {"schema": {"type": "string", "format": "binary"}}
UPLOAD_SCHEMA = {"requestBody": {"required": True, "content": {
    "image/jpeg": BINARY, "image/png": BINARY,
    "multipart/form-data": {"schema": {"type": "object", "required": ["file"], "properties": {
        "file": BINARY["schema"],
    }}},
}}}


def image_http_error(exc):
    if isinstance(exc, ScopeDenied):
        return HTTPException(403, "Image access requires a farmer account.")
    if isinstance(exc, ImageError):
        return HTTPException(exc.status, {"code": exc.code, "message": str(exc)},
                             headers={"Cache-Control": "no-store"})
    return HTTPException(503, "Image data service unavailable.")


def image_routes(subject, *, public=False):
    prefix = "/api/public/images" if public else "/api/images"
    router = APIRouter(prefix=prefix, tags=["Crop images"])

    def image_service(request):
        return request.app.state.guest_images if public else request.app.state.images

    def run(response, operation, *args):
        response.headers["Cache-Control"] = "no-store"
        try:
            return operation(*args)
        except (ScopeDenied, ImageError, SQLAlchemyError) as exc:
            raise image_http_error(exc) from None

    @router.post("", response_model=ImageReceipt, status_code=201, openapi_extra=UPLOAD_SCHEMA)
    async def upload(request: Request, response: Response, verified: str = Depends(subject)):
        images = image_service(request)
        try:
            await run_in_threadpool(images.authorize, verified)
            raw = await read_upload(request, images.settings.max_bytes, {"image/jpeg", "image/png"})
            response.headers["Cache-Control"] = "no-store"
            return await run_in_threadpool(images.upload, verified, raw)
        except UploadError as exc:
            messages = {413: "The image exceeds the upload limit.", 415: "Choose a JPEG or PNG image.",
                        422: "Send one image in the file field."}
            raise image_http_error(ImageError(exc.status, exc.code, messages[exc.status])) from None
        except (ScopeDenied, ImageError, SQLAlchemyError) as exc:
            raise image_http_error(exc) from None

    @router.get("/{image_id}", response_model=ImageReceipt)
    def quality(image_id: UUID, request: Request, response: Response, verified: str = Depends(subject)):
        return run(response, image_service(request).get, verified, image_id)

    @router.get("", response_model=list[ImageReceipt])
    def uploads(request: Request, response: Response, verified: str = Depends(subject),
                limit: int = Query(20, ge=1, le=50), offset: int = Query(0, ge=0, le=10000)):
        return run(response, image_service(request).list, verified, limit, offset)

    @router.post("/{image_id}/analyze", response_model=RecordedAnalysis)
    def analyze(image_id: UUID, payload: AnalyzeRequest, request: Request, response: Response,
                verified: str = Depends(subject)):
        if not payload.question.strip():
            raise HTTPException(422, "Question must contain text.")
        question = Question(text="Review this crop photo with the farmer’s follow-up answers."
                            if payload.follow_up else payload.question, language=payload.language, image_id=image_id)
        handoff = None if public else request.app.state.handoff
        return run(response, analyze_question, request.app.state.service, handoff,
                   image_service(request), question, verified, payload.crop, payload.follow_up)

    @router.get("/{image_id}/analyses", response_model=list[RecordedAnalysis])
    def history(image_id: UUID, request: Request, response: Response, verified: str = Depends(subject),
                limit: int = Query(20, ge=1, le=50), offset: int = Query(0, ge=0, le=10000)):
        return run(response, image_service(request).history, verified, image_id, limit, offset)

    return router
