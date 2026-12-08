"""Short-lived, browser-isolated crop uploads for visitors."""

import re
from collections import OrderedDict, deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from secrets import token_urlsafe
from threading import Lock
from time import monotonic
from uuid import uuid4

from fastapi import Request, Response

from backend.auth.browser import COOKIE_OPTIONS, require_browser_write
from backend.images.errors import ImageError
from backend.images.guidance import retake_guidance
from backend.images.models import ImageReceipt, RecordedAnalysis
from backend.images.quality import ValidatedImage, validate_image
from backend.images.service import CropImages, prepare_follow_up

COOKIE = "__Host-kisanvaani_guest"
LIFETIME = 30 * 60


def guest_owner(request: Request, response: Response) -> str:
    owner = request.cookies.get(COOKIE, "")
    if not re.fullmatch(r"[A-Za-z0-9_-]{43}", owner):
        owner = ""
    if request.method == "POST":
        require_browser_write(request)
        request.app.state.guest_budget.reserve()
        if not owner and request.url.path.rstrip("/") == "/api/public/images":
            owner = token_urlsafe(32)
            response.set_cookie(COOKIE, owner, max_age=LIFETIME, **COOKIE_OPTIONS)
    return owner


@dataclass
class Upload:
    owner: str
    image: ValidatedImage
    receipt: ImageReceipt
    expires: float
    analyses: deque[RecordedAnalysis] = field(default_factory=lambda: deque(maxlen=5))


class GuestImages(CropImages):
    def __init__(self, provider, settings):
        super().__init__(None, provider, settings)
        self.uploads = OrderedDict()
        self.lock = Lock()

    def _prune(self):
        now = monotonic()
        while self.uploads and next(iter(self.uploads.values())).expires <= now:
            self.uploads.popitem(last=False)

    def _owned(self, owner, image_id):
        self._prune()
        upload = self.uploads.get(image_id)
        if not owner or upload is None or upload.owner != owner:
            raise ImageError(404, "image_not_found", "Image not found, or the guest upload expired.")
        return upload

    def authorize(self, owner):
        if not owner:
            raise ImageError(403, "guest_cookie_required", "Guest uploads require browser cookies.")

    def upload(self, owner, raw):
        self.authorize(owner)
        image = validate_image(raw, max_bytes=self.settings.max_bytes, max_pixels=self.settings.max_pixels,
                               min_side=self.settings.min_side)
        receipt = ImageReceipt(image_id=uuid4(), quality=image.quality, created_at=datetime.now(timezone.utc),
                               guidance=retake_guidance(image.quality.issues, "en"))
        with self.lock:
            self._prune()
            owned = [key for key, upload in self.uploads.items() if upload.owner == owner]
            if len(owned) >= 4:
                del self.uploads[owned[0]]
            if len(self.uploads) >= 32:
                self.uploads.popitem(last=False)
            self.uploads[receipt.image_id] = Upload(owner, image, receipt, monotonic() + LIFETIME)
        return receipt

    def get(self, owner, image_id):
        with self.lock:
            return self._owned(owner, image_id).receipt

    def list(self, owner, limit, offset):
        with self.lock:
            self._prune()
            items = [upload.receipt for upload in reversed(self.uploads.values()) if owner and upload.owner == owner]
            return items[offset:offset + limit]

    def history(self, owner, image_id, limit, offset):
        with self.lock:
            items = list(reversed(self._owned(owner, image_id).analyses))
            return items[offset:offset + limit]

    def analyze(self, owner, question, *, crop, run, persist_ticket, follow_up=None):
        with self.lock:
            upload = self._owned(owner, question.image_id)
            previous = next((item.assistant for item in upload.analyses
                             if follow_up and item.analysis_id == follow_up.analysis_id), None)
        photo = (prepare_follow_up(previous, follow_up) if follow_up else
                 self._observe({"jpeg": upload.image.jpeg, "quality": upload.image.quality.model_dump()}, crop))
        scoped_question = (question.model_copy(update={"language": previous.language})
                           if previous and not question.language else question)
        answer = run(scoped_question, photo)
        if answer.safety_status != "rejected":
            answer.photo = photo
        record = RecordedAnalysis(analysis_id=uuid4(), image_id=question.image_id,
                                  created_at=datetime.now(timezone.utc), assistant=answer)
        with self.lock:
            self._owned(owner, question.image_id).analyses.append(record)
        return record

