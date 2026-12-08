"""Crop image API contracts."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from backend.images.observations import FollowUpAnswer
from backend.orchestrator.state import Answer, Language

QualityIssue = Literal["low_resolution", "too_dark", "overexposed", "blurry", "plant_not_visible"]


class Quality(BaseModel):
    width: int
    height: int
    issues: list[QualityIssue]
    status: Literal["pass", "retake"]


class ImageReceipt(BaseModel):
    image_id: UUID
    quality: Quality
    created_at: datetime
    guidance: list[str] = Field(default_factory=list)


class FollowUpRequest(BaseModel):
    analysis_id: UUID
    answers: list[FollowUpAnswer] = Field(min_length=1, max_length=4)


class AnalyzeRequest(BaseModel):
    question: str = Field(default="What can you see in this crop photo?", min_length=1, max_length=1500,
                          pattern=r"\S")
    language: Language | None = None
    crop: str | None = Field(default=None, min_length=1, max_length=70, pattern=r"\S")
    follow_up: FollowUpRequest | None = None


class RecordedAnalysis(BaseModel):
    analysis_id: UUID
    image_id: UUID
    created_at: datetime
    assistant: Answer
