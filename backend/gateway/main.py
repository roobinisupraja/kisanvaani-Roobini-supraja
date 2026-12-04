"""FastAPI entry point for the KisanVaani agent workflow."""

from contextlib import asynccontextmanager, nullcontext

import jwt
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.exc import SQLAlchemyError

from backend.auth.tokens import signing_key, verify
from backend.database.assistant_queries import Database, ScopeDenied, assistant_engine
from backend.expert_handoff.routes import ticket_routes
from backend.expert_handoff.service import Handoff
from backend.gateway.assistant import answer_question
from backend.gateway.dashboard import dashboard_routes
from backend.images.errors import ImageError
from backend.images.provider import configured_provider
from backend.images.routes import image_http_error, image_routes
from backend.images.service import CropImages, ImageSettings
from backend.orchestrator.agent_router import AGENTS
from backend.orchestrator.orchestrator import Orchestrator
from backend.orchestrator.state import Answer, Question
from backend.shared.clock import EVALUATION_NOW
from backend.voice.routes import voice_routes
from backend.voice.service import configured_voice

BEARER = HTTPBearer(auto_error=False)


def create_app(service=None, key=None, voice=None, image_provider=None, image_settings=None):
    @asynccontextmanager
    async def lifespan(api: FastAPI):
        api.state.key = key or signing_key()
        provider_context = configured_provider() if image_provider is None else nullcontext(image_provider)
        voice_context = configured_voice() if voice is None else nullcontext(voice)
        with voice_context as voice_service, provider_context as provider:
            api.state.voice = voice_service
            if service is not None:
                api.state.service = service
                api.state.handoff = Handoff(service.database)
                api.state.images = CropImages(service.database, provider, image_settings or ImageSettings.from_environment())
                yield
                return
            engine = assistant_engine()
            try:
                api.state.service = Orchestrator.from_environment(Database(engine))
                api.state.handoff = Handoff(api.state.service.database)
                api.state.images = CropImages(api.state.service.database, provider,
                                              image_settings or ImageSettings.from_environment())
                try:
                    yield
                finally:
                    api.state.service.close()
            finally:
                engine.dispose()

    api = FastAPI(title="KisanVaani Assistant", version="0.7.0", lifespan=lifespan)

    def subject(request: Request, credential: HTTPAuthorizationCredentials | None = Depends(BEARER)):
        try:
            if credential is not None:
                return verify(credential.credentials, request.app.state.key)
        except jwt.InvalidTokenError:
            pass
        raise HTTPException(401, "Valid bearer token required", headers={"WWW-Authenticate": "Bearer"})

    @api.post("/api/assistant", response_model=Answer, summary="Ask the multi-agent assistant")
    def ask(question: Question, request: Request, verified_subject: str = Depends(subject)):
        try:
            return answer_question(request.app.state.service, request.app.state.handoff,
                                   question, verified_subject, images=request.app.state.images)
        except ImageError as exc:
            raise image_http_error(exc) from None
        except ScopeDenied:
            raise HTTPException(403, "Authenticated identity is not available") from None
        except SQLAlchemyError:
            raise HTTPException(503, "Assistant data service unavailable") from None

    @api.get("/api/agents/health")
    def agents(request: Request):
        service = request.app.state.service
        return {"agents": {name: ("configured" if service.retriever or name not in {"crop_health", "schemes"}
                                else "rag_disabled") for name in AGENTS},
                "response_safety": "configured"}

    @api.get("/api/status")
    def status(request: Request):
        service = request.app.state.service
        try:
            with service.database.engine.connect() as connection:
                connection.exec_driver_sql("SET LOCAL ROLE kisanvaani_assistant")
                connection.exec_driver_sql("SELECT 1")
            database = "ready"
        except SQLAlchemyError:
            database = "unavailable"
        rag = "disabled"
        if service.retriever:
            try:
                store = service.retriever.store
                rag = "ready" if store.client.collection_exists(store.collection) else "unavailable"
            except Exception:
                rag = "unavailable"
        return {"status": "ready" if database == "ready" and rag != "unavailable" else "degraded",
                "database": database, "rag": rag, "evaluation_clock": EVALUATION_NOW}

    @api.get("/healthz", include_in_schema=False)
    def health():
        return {"status": "alive"}

    @api.get("/readyz", include_in_schema=False)
    def readiness(request: Request):
        details = status(request)
        try:
            with request.app.state.service.database.engine.connect() as connection:
                connection.exec_driver_sql("SET LOCAL ROLE kisanvaani_assistant")
                connection.exec_driver_sql("SELECT 1 FROM public.escalation_tickets LIMIT 0")
                connection.exec_driver_sql("SELECT 1 FROM public.crop_images LIMIT 0")
                connection.exec_driver_sql("SELECT 1 FROM public.crop_image_analyses LIMIT 0")
        except SQLAlchemyError:
            details["status"] = "degraded"
        if details["status"] != "ready":
            raise HTTPException(503, "Assistant dependencies are not ready")
        return {"status": "ready"}

    api.include_router(ticket_routes(subject))
    api.include_router(dashboard_routes(subject))
    api.include_router(voice_routes(subject))
    api.include_router(image_routes(subject))
    return api


app = create_app()
