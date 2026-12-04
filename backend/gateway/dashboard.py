"""Authenticated profile and a read-only dashboard sourced from existing agents."""

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel
from sqlalchemy.exc import SQLAlchemyError

from backend.database.assistant_queries import ScopeDenied
from backend.orchestrator.intent_classifier import CROPS
from backend.orchestrator.state import Actor, Answer, Question


class Profile(Actor):
    name: str


class SchemeSummary(BaseModel):
    scheme_id: str
    name: str
    current_document: str


class Overview(BaseModel):
    weather: Answer | None
    market: list[Answer]
    schemes: list[SchemeSummary]


def dashboard_routes(subject):
    router = APIRouter(tags=["Dashboard"])

    @router.get("/api/session", response_model=Profile)
    def profile(request: Request, response: Response, verified: str = Depends(subject)):
        response.headers["Cache-Control"] = "no-store"
        try:
            with request.app.state.service.database.session(verified) as (query, actor):
                if actor.role == "farmer":
                    person = query.rows("farmers", ("name",), farmer_id=actor.subject)[0]
                else:
                    person = query.rows("staff", ("name",), staff_id=actor.subject)[0]
                return Profile(**actor.model_dump(), name=person["name"])
        except ScopeDenied:
            raise HTTPException(403, "Authenticated identity is not available") from None
        except SQLAlchemyError:
            raise HTTPException(503, "Profile data is unavailable") from None

    @router.get("/api/dashboard", response_model=Overview)
    def overview(request: Request, response: Response, verified: str = Depends(subject)):
        response.headers["Cache-Control"] = "no-store"
        service = request.app.state.service
        try:
            with service.database.session(verified) as (query, actor):
                if actor.role != "farmer":
                    raise ScopeDenied
                farmer = query.rows("farmers", ("crops", "state"), farmer_id=actor.subject)[0]
                rows = query.rows("schemes", ("scheme_id", "name", "current_document", "states"),
                                  order=("scheme_id",), domain="schemes")
                schemes = [SchemeSummary(**row) for row in rows
                           if "ALL" in row["states"] or farmer["state"] in row["states"]]

            def lookup(question):
                answer = service.ask(Question(text=question, language=actor.language), verified)
                return answer if answer.safety_status == "approved" and answer.evidence else None

            weather = lookup("What is the weather tomorrow?")
            quotes = [lookup(f"{crop} mandi price") for crop in farmer["crops"] if crop in CROPS]
            return Overview(weather=weather, market=[quote for quote in quotes if quote], schemes=schemes)
        except ScopeDenied:
            raise HTTPException(403, "Dashboard access requires a farmer account") from None
        except SQLAlchemyError:
            raise HTTPException(503, "Dashboard data is unavailable") from None

    return router
