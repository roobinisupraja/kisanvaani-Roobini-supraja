"""Typed data exchanged between assistant workflow nodes."""

from datetime import date as Date, datetime as DateTime
from decimal import Decimal
from typing import Literal, TypedDict
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from backend.images.observations import FollowUpQuestion, PhotoContext

Language = Literal["en", "hi", "mr", "te", "ta", "hi-en"]
Value = str | int | float | Decimal | Date | DateTime | bool | None
Status = Literal["answer", "caveat", "clarify", "escalate", "reject"]


class Question(BaseModel):
    text: str = Field(min_length=1, max_length=1500)
    language: Language | None = None
    farmer_id: str | None = Field(default=None, pattern=r"^F[0-9]{4}$")
    image_id: UUID | None = None

    @field_validator("text")
    @classmethod
    def check_text(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Question must contain text")
        return value


class Actor(BaseModel):
    subject: str
    role: Literal["farmer", "field_officer", "expert", "admin", "guest"]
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


class PhotoExplanation(BaseModel):
    title: str
    source: Source
    provenance: Literal["synthetic_training"] = "synthetic_training"
    matching_signs: list[str]
    reported_signs: list[str] = Field(default_factory=list)
    reported_absent_signs: list[str] = Field(default_factory=list)
    category: Literal["pest", "disease"] | None = None
    rationale: str | None = None
    publisher: str | None = None
    regions: list[str] = Field(default_factory=list)
    unverified_signs: list[str]
    checks: list[str]


class PhotoAdvisory(BaseModel):
    crop: str
    evidence_status: Literal["limited", "expert_review"]
    explanations: list[PhotoExplanation] = Field(default_factory=list)
    follow_up_questions: list[FollowUpQuestion] = Field(default_factory=list)
    evidence_gap: Literal["unsupported_crop", "uncertain_photo", "no_matching_signs",
                          "no_applicable_source", "outside_guide_region", "retrieval_unavailable"] | None = None
    inspection_steps: list[str] = Field(default_factory=list)
    comparison: str | None = None


class AgentResult(BaseModel):
    domain: str
    status: Status
    message: str
    evidence: list[Evidence] = Field(default_factory=list)
    photo_advisory: PhotoAdvisory | None = None


class Escalation(BaseModel):
    status: Literal["pending_handoff", "ticket_created"] = "pending_handoff"
    domains: list[str]
    reasons: list[str]
    language: Language
    ticket_id: UUID | None = None
    ticket_status: Literal["PENDING", "ASSIGNED"] | None = None
    message: str | None = None


class SafetyDecision(BaseModel):
    domain: str
    code: Literal["APPROVED", "APPROVED_WITH_CAVEAT", "REJECTED", "NEEDS_CLARIFICATION", "ESCALATION_REQUIRED"]
    reason: str
    sources: list[Source] = Field(default_factory=list)


class Answer(BaseModel):
    answer: str
    language: Language
    domains: list[str]
    safety_status: Literal["approved", "rejected", "clarification", "escalation"]
    outcome: Status
    evidence: list[Evidence] = Field(default_factory=list)
    confidence: float = Field(ge=0, le=1)
    escalation: Escalation | None = None
    safety_decisions: list[SafetyDecision] = Field(default_factory=list)
    photo: PhotoContext | None = None
    photo_advisory: PhotoAdvisory | None = None


class State(TypedDict, total=False):
    question: Question
    actor: Actor
    language: Language
    intent: str
    domains: list[str]
    results: list[AgentResult]
    validated: list[AgentResult]
    answer: Answer
