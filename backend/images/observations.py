"""Constrained visual observations. Provider prose never becomes advice."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

PlantPart = Literal["leaf", "stem", "fruit", "root", "flower", "whole_plant", "unclear"]
Symptom = Literal["spots", "yellowing", "browning", "wilting", "holes", "discoloration",
                  "visible_insects", "powdery_surface", "distortion", "no_obvious_damage",
                  "twisting", "curling", "dark_coating", "larvae", "spindle_shaped_spots",
                  "yellow_green_mottling", "raised_reddish_brown_spots"]


class Observation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    part: PlantPart
    symptom: Symptom
    severity: Literal["minor", "moderate", "extensive"] | None = None
    affected_areas: int | None = Field(default=None, ge=1, le=100)
    distribution: Literal["isolated", "clustered", "scattered", "widespread"] | None = None


class VisionResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    plant_visible: bool
    observations: list[Observation] = Field(max_length=5)
    confidence: float | None = Field(default=None, ge=0, le=1)
    detail_quality: Literal["clear", "limited", "insufficient"] | None = None
    limitations: list[Literal["blur", "low_light", "glare", "partial_view", "small_subject",
                              "fine_details_unclear"]] = Field(default_factory=list, max_length=6)


class FollowUpOption(BaseModel):
    id: str
    label: str
    sign: Observation | None = None


class FollowUpQuestion(BaseModel):
    id: str
    prompt: str
    kind: Literal["single", "multiple", "text"]
    options: list[FollowUpOption] = Field(default_factory=list)


class FollowUpAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question_id: str = Field(max_length=40)
    choices: list[Annotated[str, Field(max_length=40)]] = Field(default_factory=list, max_length=5)
    text: str | None = Field(default=None, max_length=240)


VisionFailureCategory = Literal["temporary", "rate_limited", "timeout", "network",
                                "configuration", "request_rejected", "invalid_response"]


class PhotoContext(BaseModel):
    status: Literal["ready", "retake", "vision_unavailable", "vision_failed", "uncertain"]
    crop: str | None = None
    vision: VisionResult | None = None
    failure_category: VisionFailureCategory | None = None
    farmer_signs: list[Observation] = Field(default_factory=list)
    farmer_absent_signs: list[Observation] = Field(default_factory=list)
    follow_up_answers: list[FollowUpAnswer] = Field(default_factory=list)
