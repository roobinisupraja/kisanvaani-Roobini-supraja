"""Typed data exchanged between assistant workflow nodes."""

from datetime import date as Date, datetime as DateTime
from decimal import Decimal
from typing import Literal, TypedDict

from pydantic import BaseModel, Field

Language = Literal["en", "hi", "mr", "te", "ta", "hi-en"]
Value = str | int | float | Decimal | Date | DateTime | bool | None
Status = Literal["answer", "caveat", "clarify", "escalate", "reject"]


class Question(BaseModel):
    text: str = Field(min_length=1, max_length=1500)
    language: Language | None = None
    farmer_id: str | None = Field(default=None, pattern=r"^F[0-9]{4}$")


class Actor(BaseModel):
    subject: str
    role: Literal["farmer", "field_officer", "expert", "admin"]
    district: str | None = None
    language: Language = "en"


class Source(BaseModel):
    path: str
    date: Date | DateTime | None = None
    record: str | None = None
    page: int | None = None
    section: str | None = None
    version: int | None = None


class Evidence(BaseModel):
    source: Source
    facts: dict[str, Value] = Field(default_factory=dict)
    owner: str | None = None
    score: float = Field(default=1, ge=0, le=1)


class AgentResult(BaseModel):
    domain: str
    status: Status
    message: str
    evidence: list[Evidence] = Field(default_factory=list)


class Escalation(BaseModel):
    status: Literal["pending_handoff"] = "pending_handoff"
    domains: list[str]
    reasons: list[str]
    language: Language


class Answer(BaseModel):
    answer: str
    language: Language
    domains: list[str]
    safety_status: Literal["approved", "rejected", "clarification", "escalation"]
    outcome: Status
    evidence: list[Evidence] = Field(default_factory=list)
    confidence: float = Field(ge=0, le=1)
    escalation: Escalation | None = None


class State(TypedDict, total=False):
    question: Question
    actor: Actor
    language: Language
    intent: str
    domains: list[str]
    results: list[AgentResult]
    validated: list[AgentResult]
    answer: Answer
