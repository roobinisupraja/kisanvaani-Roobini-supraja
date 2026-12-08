"""Owner-scoped crop images and shared assistant analysis history."""

import os
from dataclasses import dataclass
from uuid import UUID, uuid4

from sqlalchemy import text

from backend.database.assistant_queries import ScopeDenied
from backend.expert_handoff.service import Handoff
from backend.images.errors import ImageError
from backend.images.guidance import retake_guidance
from backend.images.models import FollowUpRequest, ImageReceipt, Quality, RecordedAnalysis
from backend.images.observations import PhotoContext
from backend.images.provider import VisionFailure, VisionProvider
from backend.images.quality import validate_image
from backend.orchestrator.intent_classifier import language_of, normalize
from backend.orchestrator.state import Question


def prepare_follow_up(previous, submission: FollowUpRequest):
    if previous is None:
        raise ImageError(404, "analysis_not_found", "The earlier photo analysis is unavailable.")
    advisory = previous.photo_advisory
    if (not advisory or not advisory.follow_up_questions or not previous.photo
            or previous.photo.status not in {"ready", "uncertain"}):
        raise ImageError(422, "follow_up_unavailable", "This analysis has no follow-up questions.")
    questions = {item.id: item for item in advisory.follow_up_questions}
    seen, signs, absent = set(), [], []
    for answer in submission.answers:
        item = questions.get(answer.question_id)
        choices = set(answer.choices)
        options = {option.id: option for option in item.options} if item else {}
        if (not item or item.id in seen or len(choices) != len(answer.choices) or choices - options.keys()
                or (item.kind == "single" and len(choices) != 1)
                or (item.kind == "multiple" and (not choices or len(choices) > 1 and choices & {"not_sure", "none"}))
                or (item.kind == "text" and (choices or not (answer.text or "").strip()))
                or (item.kind != "text" and answer.text is not None)):
            raise ImageError(422, "invalid_follow_up", "Choose one of the listed options or select Not sure.")
        seen.add(item.id)
        signs.extend(options[choice].sign for choice in answer.choices if options[choice].sign)
        yes_option = options.get("yes")
        if choices == {"no"} and yes_option and yes_option.sign:
            absent.append(yes_option.sign)
    return previous.photo.model_copy(update={
        "crop": advisory.crop, "farmer_signs": signs, "farmer_absent_signs": absent,
        "follow_up_answers": submission.answers,
    })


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
        except VisionFailure as exc:
            return PhotoContext(status="vision_failed", crop=crop, failure_category=exc.category)
        if not vision.plant_visible or vision.detail_quality == "insufficient":
            return PhotoContext(status="retake", crop=crop, vision=vision)
        uncertain = (not vision.observations or vision.confidence is None
                     or vision.confidence < self.settings.min_vision_confidence)
        return PhotoContext(status="uncertain" if uncertain else "ready", crop=crop, vision=vision)

    def analyze(self, subject, question: Question, *, crop, run, persist_ticket, follow_up=None):
        previous = None
        with self.database.session(subject) as (queries, actor):
            self._require_farmer(actor)
            row = self._find(queries, question.image_id, content=follow_up is None)
            if follow_up:
                data = queries.connection.execute(text("""
                    SELECT analysis_id, image_id, created_at, assistant
                    FROM public.crop_image_analyses WHERE image_id = :image_id AND analysis_id = :analysis_id
                """), {"image_id": question.image_id, "analysis_id": follow_up.analysis_id}).mappings().one_or_none()
                previous = RecordedAnalysis(**data).assistant if data else None
            language = question.language or (
                previous.language if previous else language_of(normalize(question.text), actor.language)
            )
        photo = prepare_follow_up(previous, follow_up) if follow_up else self._observe(row, crop)
        scoped_question = question.model_copy(update={"language": language})
        answer = run(scoped_question, photo)
        if answer.safety_status != "rejected":
            answer.photo = photo
        with self.database.session(subject, write=True) as session:
            queries, actor = session
            self._require_farmer(actor)
            if previous and previous.escalation and previous.escalation.ticket_id and answer.escalation:
                answer.escalation = answer.escalation.model_copy(update={
                    "ticket_id": previous.escalation.ticket_id, "status": previous.escalation.status,
                    "ticket_status": previous.escalation.ticket_status,
                    "message": Handoff.message(previous.escalation.ticket_status, answer.language),
                })
            else:
                persist_ticket(scoped_question, answer, session)
            record = queries.connection.execute(text("""
                INSERT INTO public.crop_image_analyses(analysis_id, image_id, farmer_id, assistant)
                VALUES (:analysis_id, :image_id, :farmer, CAST(:assistant AS jsonb))
                RETURNING analysis_id, image_id, created_at, assistant
            """), {"analysis_id": uuid4(), "image_id": question.image_id, "farmer": actor.subject,
                   "assistant": answer.model_dump_json()}).mappings().one()
            return RecordedAnalysis(**record)
