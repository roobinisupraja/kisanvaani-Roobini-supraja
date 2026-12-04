"""Constrained visual observations. Provider prose never becomes advice."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

PlantPart = Literal["leaf", "stem", "fruit", "root", "flower", "whole_plant", "unclear"]
Symptom = Literal["spots", "yellowing", "browning", "wilting", "holes", "discoloration",
                  "visible_insects", "powdery_surface", "distortion", "no_obvious_damage"]


class Observation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    part: PlantPart
    symptom: Symptom


class VisionResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    plant_visible: bool
    observations: list[Observation] = Field(max_length=5)
    confidence: float | None = Field(default=None, ge=0, le=1)


class PhotoContext(BaseModel):
    status: Literal["ready", "retake", "vision_unavailable", "vision_failed", "uncertain"]
    crop: str | None = None
    vision: VisionResult | None = None
