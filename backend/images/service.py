"""Owner-scoped crop images and shared assistant analysis history."""

import os
from dataclasses import dataclass
from uuid import UUID, uuid4

from sqlalchemy import text

from backend.database.assistant_queries import ScopeDenied
from backend.images.errors import ImageError
from backend.images.guidance import retake_guidance
from backend.images.models import ImageReceipt, Quality, RecordedAnalysis
from backend.images.observations import PhotoContext
from backend.images.provider import VisionFailure, VisionProvider
from backend.images.quality import validate_image
from backend.orchestrator.state import Question


@dataclass(frozen=True)
class ImageSettings:
    max_bytes: int = 5 * 1024 * 1024
    max_pixels: int = 16_000_000
    min_side: int = 256
    min_vision_confidence: float = 0.65

    def __post_init__(self):
        if (not 1024 <= self.max_bytes <= 8 * 1024 * 1024 or not 1 <= self.max_pixels <= 24_000_000
                or self.min_side < 1 or self.min_side ** 2 > self.max_pixels
                or not 0 <= self.min_vision_confidence <= 1):
            raise ValueError("Invalid image upload limits or confidence threshold")

    @classmethod
    def from_environment(cls):
        return cls(
            max_bytes=int(os.getenv("IMAGE_MAX_UPLOAD_BYTES", str(cls.max_bytes))),
            max_pixels=int(os.getenv("IMAGE_MAX_PIXELS", str(cls.max_pixels))),
            min_side=int(os.getenv("IMAGE_MIN_SIDE", str(cls.min_side))),
            min_vision_confidence=float(os.getenv("IMAGE_MIN_VISION_CONFIDENCE", str(cls.min_vision_confidence))),
        )


class CropImages:
    def __init__(self, database, provider: VisionProvider | None, settings: ImageSettings):
        self.database, self.provider, self.settings = database, provider, settings

    def authorize(self, subject):
        with self.database.session(subject) as (_, actor):
            self._require_farmer(actor)

    @staticmethod
    def _require_farmer(actor):
        if actor.role != "farmer":
            raise ScopeDenied

    @staticmethod
    def _find(queries, image_id, *, content=False):
        columns = "image_id, quality, created_at, jpeg" if content else "image_id, quality, created_at"
        row = queries.connection.execute(text(
            f"SELECT {columns} FROM public.crop_images WHERE image_id = :id"
        ), {"id": image_id}).mappings().one_or_none()
        if row is None:
            raise ImageError(404, "image_not_found", "Image not found.")
        return dict(row)

    @staticmethod
    def _receipt(row, language):
        quality = Quality.model_validate(row["quality"])
        return ImageReceipt(image_id=row["image_id"], created_at=row["created_at"], quality=quality,
                            guidance=retake_guidance(quality.issues, language))

    def upload(self, subject, raw):
        image = validate_image(raw, max_bytes=self.settings.max_bytes,
                               max_pixels=self.settings.max_pixels, min_side=self.settings.min_side)
        with self.database.session(subject, write=True) as (queries, actor):
            self._require_farmer(actor)
            row = queries.connection.execute(text("""
                INSERT INTO public.crop_images(image_id, farmer_id, jpeg, quality)
                VALUES (:id, :farmer, :jpeg, CAST(:quality AS jsonb))
                RETURNING image_id, quality, created_at
            """), {"id": uuid4(), "farmer": actor.subject, "jpeg": image.jpeg,
                   "quality": image.quality.model_dump_json()}).mappings().one()
            return self._receipt(row, actor.language)

    def get(self, subject, image_id: UUID):
        with self.database.session(subject) as (queries, actor):
            self._require_farmer(actor)
            return self._receipt(self._find(queries, image_id), actor.language)

    def list(self, subject, limit: int, offset: int):
        with self.database.session(subject) as (queries, actor):
            self._require_farmer(actor)
            rows = queries.connection.execute(text("""
                SELECT image_id, quality, created_at FROM public.crop_images
                ORDER BY created_at DESC, image_id DESC LIMIT :limit OFFSET :offset
            """), {"limit": limit, "offset": offset}).mappings()
            return [self._receipt(row, actor.language) for row in rows]

    def history(self, subject, image_id: UUID, limit: int, offset: int):
        with self.database.session(subject) as (queries, actor):
            self._require_farmer(actor)
            self._find(queries, image_id)
            rows = queries.connection.execute(text("""
                SELECT analysis_id, image_id, created_at, assistant
                FROM public.crop_image_analyses WHERE image_id = :id
                ORDER BY created_at DESC, analysis_id DESC LIMIT :limit OFFSET :offset
            """), {"id": image_id, "limit": limit, "offset": offset}).mappings()
            return [RecordedAnalysis(**row) for row in rows]

    def _observe(self, row, crop):
        if row["quality"]["status"] == "retake":
            return PhotoContext(status="retake", crop=crop)
        if self.provider is None:
            return PhotoContext(status="vision_unavailable", crop=crop)
        try:
            vision = self.provider.observe(row["jpeg"])
        except VisionFailure:
            return PhotoContext(status="vision_failed", crop=crop)
        if not vision.plant_visible:
            return PhotoContext(status="retake", crop=crop, vision=vision)
        uncertain = (not vision.observations or vision.confidence is None
                     or vision.confidence < self.settings.min_vision_confidence)
        return PhotoContext(status="uncertain" if uncertain else "ready", crop=crop, vision=vision)

    def analyze(self, subject, question: Question, *, crop, run, persist_ticket):
        with self.database.session(subject) as (queries, actor):
            self._require_farmer(actor)
            row = self._find(queries, question.image_id, content=True)
            language = question.language or actor.language
        photo = self._observe(row, crop)
        scoped_question = question.model_copy(update={"language": language})
        answer = run(scoped_question, photo)
        if answer.safety_status != "rejected":
            answer.photo = photo
        with self.database.session(subject, write=True) as session:
            queries, actor = session
            self._require_farmer(actor)
            persist_ticket(scoped_question, answer, session)
            record = queries.connection.execute(text("""
                INSERT INTO public.crop_image_analyses(analysis_id, image_id, farmer_id, assistant)
                VALUES (:analysis_id, :image_id, :farmer, CAST(:assistant AS jsonb))
                RETURNING analysis_id, image_id, created_at, assistant
            """), {"analysis_id": uuid4(), "image_id": question.image_id, "farmer": actor.subject,
                   "assistant": answer.model_dump_json()}).mappings().one()
            return RecordedAnalysis(**record)
