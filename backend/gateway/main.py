"""FastAPI entry point for the KisanVaani agent workflow."""

from contextlib import asynccontextmanager

import jwt
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.exc import SQLAlchemyError

from backend.auth.tokens import signing_key, verify
from backend.database.assistant_queries import Database, ScopeDenied, assistant_engine
from backend.orchestrator.agent_router import AGENTS
from backend.orchestrator.orchestrator import Orchestrator
from backend.orchestrator.state import Answer, Question
from backend.shared.clock import EVALUATION_NOW

BEARER = HTTPBearer(auto_error=False)


def create_app(service=None, key=None):
    @asynccontextmanager
    async def lifespan(api: FastAPI):
        api.state.key = key or signing_key()
        if service is not None:
            api.state.service = service
            yield
            return
        engine = assistant_engine()
        try:
            api.state.service = Orchestrator.from_environment(Database(engine))
            try:
                yield
            finally:
                api.state.service.close()
        finally:
            engine.dispose()

    api = FastAPI(title="KisanVaani Assistant", version="0.3.0", lifespan=lifespan)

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
            return request.app.state.service.ask(question, verified_subject)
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

    return api


app = create_app()
