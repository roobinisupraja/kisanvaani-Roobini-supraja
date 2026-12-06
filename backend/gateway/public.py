"""Guest endpoints backed by explicitly public agricultural data."""

from collections import deque
from threading import Lock
from time import monotonic

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy.exc import SQLAlchemyError

from backend.database.assistant_queries import ScopeDenied
from backend.gateway.assistant import answer_question
from backend.gateway.dashboard import Overview, SchemeSummary
from backend.images.errors import ImageError
from backend.images.routes import image_http_error
from backend.orchestrator.intent_classifier import CROPS, DISTRICTS
from backend.orchestrator.state import Answer, Question
from backend.voice.routes import voice_routes
from backend.images.routes import image_routes
from backend.gateway.guest_images import guest_owner


class GuestBudget:
    """Process-local bound on anonymous work and provider consumption."""

    def __init__(self, limit=60):
        self.limit = limit
        self.calls = deque()
        self.lock = Lock()

    def reserve(self):
        with self.lock:
            now = monotonic()
            while self.calls and self.calls[0] <= now - 60:
                self.calls.popleft()
            if len(self.calls) >= self.limit:
                raise HTTPException(429, "Guest requests are busy. Try again shortly.",
                                    headers={"Retry-After": "60"})
            self.calls.append(now)


def public_routes():
    router = APIRouter(tags=["Public farmer tools"])

    @router.get("/api/public/dashboard", response_model=Overview)
    def overview(request: Request, response: Response):
        response.headers["Cache-Control"] = "public, max-age=60"
        service = request.app.state.service
        try:
            with service.database.public_session() as query:
                schemes = [SchemeSummary(**row) for row in query.rows(
                    "schemes", ("scheme_id", "name", "current_document"), order=("scheme_id",))]
            # Show a clearly labeled district sample without assuming the visitor's location.
            weather = service.ask_public(Question(text=f"What is the weather tomorrow in {next(iter(DISTRICTS))}?"))
            quotes = [service.ask_public(Question(text=f"{crop} prices across mandis")) for crop in CROPS]
            return Overview(weather=weather if weather.safety_status == "approved" and weather.evidence else None,
                            market=[quote for quote in quotes if quote.safety_status == "approved" and quote.evidence], schemes=schemes)
        except SQLAlchemyError:
            raise HTTPException(503, "Dashboard data is unavailable") from None

    @router.post("/api/public/assistant", response_model=Answer)
    def ask(question: Question, request: Request, response: Response, owner: str = Depends(guest_owner)):
        response.headers["Cache-Control"] = "no-store"
        try:
            return answer_question(request.app.state.service, None, question, owner,
                                   images=request.app.state.guest_images)
        except ImageError as exc:
            raise image_http_error(exc) from None
        except ScopeDenied:
            raise HTTPException(403, "Private records require a cooperative account") from None
        except SQLAlchemyError:
            raise HTTPException(503, "Assistant data service unavailable") from None

    router.include_router(image_routes(guest_owner, public=True))
    router.include_router(voice_routes(guest_owner, public=True))
    return router

