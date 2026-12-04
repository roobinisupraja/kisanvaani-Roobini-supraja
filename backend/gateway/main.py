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
from backend.orchestrator.agent_router import AGENTS
from backend.orchestrator.orchestrator import Orchestrator
from backend.orchestrator.state import Answer, Question
from backend.shared.clock import EVALUATION_NOW
from backend.voice.routes import voice_routes
from backend.voice.service import configured_voice

BEARER = HTTPBearer(auto_error=False)


def create_app(service=None, key=None, voice=None):
    @asynccontextmanager
    async def lifespan(api: FastAPI):
        api.state.key = key or signing_key()
        with configured_voice() if voice is None else nullcontext(voice) as voice_service:
            api.state.voice = voice_service
            if service is not None:
                api.state.service = service
                api.state.handoff = Handoff(service.database)
                yield
                return
            engine = assistant_engine()
            try:
                api.state.service = Orchestrator.from_environment(Database(engine))
                api.state.handoff = Handoff(api.state.service.database)
                try:
                    yield
                finally:
                    api.state.service.close()
            finally:
                engine.dispose()

    api = FastAPI(title="KisanVaani Assistant", version="0.5.0", lifespan=lifespan)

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
                                   question, verified_subject)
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

    api.include_router(ticket_routes(subject))
    api.include_router(voice_routes(subject))
    return api


app = create_app()
