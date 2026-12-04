"""Handoff API contracts."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from backend.orchestrator.state import Language, Source

TicketStatus = Literal["PENDING", "ASSIGNED", "IN_REVIEW", "ANSWERED", "CLOSED"]


class TicketEvent(BaseModel):
    old_status: TicketStatus | None
    new_status: TicketStatus
    occurred_at: datetime
    assigned_expert_id: str | None


class Ticket(BaseModel):
    ticket_id: UUID
    farmer_id: str
    district: str
    question: str
    language: Language
    category: str
    assigned_expert_id: str | None
    evidence: list[Source]
    priority: Literal["NORMAL", "HIGH"]
    status: TicketStatus
    created_at: datetime
    updated_at: datetime
    expert_response: str | None
    resolved_at: datetime | None
    message: str
    history: list[TicketEvent] = Field(default_factory=list)


class Assignment(BaseModel):
    expert_id: str = Field(pattern=r"^S[0-9]{3}$")


class StatusUpdate(BaseModel):
    status: Literal["IN_REVIEW", "CLOSED"]


class ExpertResponse(BaseModel):
    response: str = Field(min_length=1, max_length=3000)
