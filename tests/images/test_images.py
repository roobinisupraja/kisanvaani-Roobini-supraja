"""Deterministic quality tests and live owner-scoped photo workflow tests."""

import io
import json
import os
import unittest
import wave
from pathlib import Path
from unittest.mock import patch
from uuid import UUID

import httpx
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import text

from backend.auth.tokens import issue
from backend.database.assistant_queries import Database, assistant_engine
from backend.database.connection import database_engine
from backend.gateway.main import create_app
from backend.images.errors import ImageError
from backend.images.observations import Observation, VisionResult
from backend.images.provider import GeminiVision, VisionFailure, configured_provider
from backend.images.quality import validate_image
from backend.images.service import ImageSettings
from backend.orchestrator.orchestrator import Orchestrator
from backend.voice.providers import Transcription
from backend.voice.service import VoiceService, VoiceSettings

SAMPLES = Path(__file__).resolve().parents[2] / "data/kisanvaani-data-pack/images/quality_tests"
CLEAR = (SAMPLES / "leaf_clear_synthetic.jpg").read_bytes()
KEY = "local-image-test-signing-key-32-bytes"


def check(raw):
    return validate_image(raw, max_bytes=1024 * 1024, max_pixels=1_000_000, min_side=256)


def png(size, color):
    output = io.BytesIO()
    Image.new("RGB", size, color).save(output, "PNG")
    return output.getvalue()


def wav():
    output = io.BytesIO()
    with wave.open(output, "wb") as stream:
        stream.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
        stream.writeframes(b"\xb0\x04\x50\xfb" * 4000)
    return output.getvalue()


class FakeVision:
    def __init__(self):
        self.calls = 0
        self.failure = False
        self.result = VisionResult(plant_visible=True, confidence=0.92, observations=[
            Observation(part="leaf", symptom="powdery_surface"),
        ])

    def observe(self, jpeg):
        self.calls += 1
        if self.failure:
            raise VisionFailure
        return self.result


class ImageUnitTests(unittest.TestCase):
    def test_supplied_quality_samples(self):
        self.assertEqual(check(CLEAR).quality.status, "pass")
        for file, issue in (("leaf_blurry.jpg", "blurry"), ("leaf_too_dark.jpg", "too_dark")):
            result = check((SAMPLES / file).read_bytes()).quality
            self.assertEqual(result.status, "retake")
            self.assertIn(issue, result.issues)

    def test_png_quality_and_metadata_removal(self):
        self.assertIn("low_resolution", check(png((64, 64), "green")).quality.issues)
        self.assertIn("overexposed", check(png((400, 400), "white")).quality.issues)
        self.assertIn("plant_not_visible", check(png((400, 400), "gray")).quality.issues)
        original = Image.open(io.BytesIO(CLEAR))
        output = io.BytesIO()
        exif = Image.Exif()
        exif[270] = "private image comment"
        original.save(output, "JPEG", exif=exif)
        decoded = check(output.getvalue())
        self.assertEqual(decoded.quality.status, "pass")
        clean = Image.open(io.BytesIO(decoded.jpeg))
        self.assertFalse(clean.getexif())

    def test_upload_rejections(self):
        examples = (
            (b"", "empty_image"), (b"<html>", "unsupported_image"),
            (b"\x89PNG\r\n\x1a\n"+b"corrupted", "corrupted_image"),
            (b"x"*1_048_577, "image_too_large"), (png((1200, 1000), "black"), "image_dimensions"),
        )
        for raw, code in examples:
            with self.subTest(code=code), self.assertRaises(ImageError) as exc:
                check(raw)
            self.assertEqual(exc.exception.code, code)

    def test_gemini_contract_and_output_boundary(self):
        valid = FakeVision().result.model_dump(mode="json")

        def transport(request):
            self.assertEqual(str(request.url), "https://generativelanguage.googleapis.com/v1beta/interactions")
            self.assertEqual(request.headers["api-revision"], "2026-05-20")
            self.assertEqual(request.headers["x-goog-api-key"], "fake-key")
            body = json.loads(request.content)
            self.assertEqual(body["model"], "gemini-3.5-flash-lite")
            self.assertFalse(body["store"])
            self.assertEqual(body["input"][1]["mime_type"], "image/jpeg")
            self.assertEqual(body["response_format"]["mime_type"], "application/json")
            return httpx.Response(200, json={"status": "completed", "steps": [
                {"type": "thought"}, {"type": "model_output", "content": [
                    {"type": "text", "text": json.dumps(valid)}
                ]}
            ]})

        with httpx.Client(transport=httpx.MockTransport(transport)) as client:
            provider = GeminiVision(client, "fake-key", "gemini-3.5-flash-lite")
            self.assertEqual(provider.observe(CLEAR).observations[0].part, "leaf")
            valid["dosage"] = "malicious free text"
            with self.assertRaises(VisionFailure):
                provider.observe(CLEAR)
        with patch.dict(os.environ, {"GEMINI_API_KEY": ""}), configured_provider() as provider:
            self.assertIsNone(provider)


@unittest.skipUnless(os.getenv("RUN_IMAGE_TESTS") == "1", "requires PostgreSQL, Qdrant and migrations")
class ImageIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        engine = assistant_engine()
        cls.addClassCleanup(engine.dispose)
        cls.service = Orchestrator.from_environment(Database(engine))
        cls.addClassCleanup(cls.service.close)

    def setUp(self):
        self.vision = FakeVision()
        self.client = self.enterContext(TestClient(create_app(
            self.service, KEY, image_provider=self.vision, image_settings=ImageSettings(max_bytes=1024 * 1024)
        )))

    @staticmethod
    def headers(subject="F0001"):
        return {"Authorization": "Bearer " + issue(subject, KEY)}

    def upload(self, raw=CLEAR):
        response = self.client.post("/api/images", headers=self.headers(),
                                    files={"file": ("uploaded.jpg", raw, "image/jpeg")})
        self.assertEqual(response.status_code, 201, response.text)
        receipt = response.json()
        self.addCleanup(self.cleanup, "crop_images", UUID(receipt["image_id"]), "image_id")
        self.assertNotIn("jpeg", receipt)
        self.assertNotIn("farmer_id", receipt)
        return receipt

    @staticmethod
    def cleanup(table, value, field):
        engine = database_engine()
        try:
            with engine.begin() as connection:
                connection.execute(text(f"DELETE FROM public.{table} WHERE {field} = :id"), {"id": value})
        finally:
            engine.dispose()

    def analyze(self, image_id, **body):
        response = self.client.post(f"/api/images/{image_id}/analyze", headers=self.headers(), json=body)
        self.assertEqual(response.status_code, 200, response.text)
        data = response.json()
        escalation = data["assistant"]["escalation"]
        if escalation and escalation["ticket_id"]:
            self.addCleanup(self.cleanup, "escalation_tickets", UUID(escalation["ticket_id"]), "ticket_id")
        return data

    def test_upload_quality_and_history_are_owner_scoped(self):
        receipt = self.upload()
        image_id = receipt["image_id"]
        self.assertEqual(receipt["quality"]["status"], "pass")
        self.assertEqual(self.client.get(f"/api/images/{image_id}", headers=self.headers()).json(), receipt)
        self.assertIn(image_id, {row["image_id"] for row in
                                self.client.get("/api/images", headers=self.headers()).json()})
        other = self.headers("F0002")
        self.assertNotIn(image_id, {row["image_id"] for row in
                                   self.client.get("/api/images", headers=other).json()})
        for path in (f"/api/images/{image_id}", f"/api/images/{image_id}/analyses"):
            self.assertEqual(self.client.get(path, headers=other).status_code, 404)
        self.assertEqual(self.client.post(f"/api/images/{image_id}/analyze", headers=other, json={}).status_code, 404)
        self.assertEqual(self.client.post("/api/assistant", headers=other,
                         json={"text": "Check this", "image_id": image_id}).status_code, 404)
        self.assertEqual(self.client.get(f"/api/images/{image_id}", headers=self.headers("S900")).status_code, 403)
        self.assertEqual(self.client.get(f"/api/images/{image_id}").status_code, 401)
        self.assertEqual(self.vision.calls, 0)
        with self.service.database.session("F0002") as (queries, _):
            self.assertEqual(queries.connection.scalar(text("SELECT count(*) FROM crop_images WHERE image_id = :id"),
                                                       {"id": UUID(image_id)}), 0)

    def test_invalid_and_oversize_http(self):
        headers = dict(self.headers(), **{"Content-Type": "image/png"})
        for payload, code in ((b"x"*1_048_577, 413), (b"html", 415), (b"\x89PNG\r\n\x1a\n", 422)):
            self.assertEqual(self.client.post("/api/images", headers=headers, content=payload).status_code, code)

    def test_retake_never_calls_provider(self):
        receipt = self.upload((SAMPLES / "leaf_blurry.jpg").read_bytes())
        result = self.analyze(receipt["image_id"], crop="soybean")["assistant"]
        self.assertEqual(result["safety_status"], "clarification")
        self.assertEqual(result["safety_decisions"][0]["reason"], "retake_photo")
        self.assertEqual(self.vision.calls, 0)
        self.assertIsNone(result["escalation"])

    def test_real_rag_citation_and_typed_followup(self):
        image_id = self.upload()["image_id"]
        data = self.analyze(image_id, crop="soybean", question="What are the symptoms of soybean rust?")
        answer = data["assistant"]
        self.assertEqual(answer["safety_decisions"][0]["code"], "APPROVED_WITH_CAVEAT")
        self.assertEqual(answer["photo"]["vision"]["observations"][0]["part"], "leaf")
        self.assertTrue(all(hit["source"]["path"].endswith("soybean_guide_hi.pdf") for hit in answer["evidence"]))
        followup = self.client.post("/api/assistant", headers=self.headers(),
                                   json={"text": "Is this soybean rust?", "image_id": image_id})
        self.assertEqual(followup.status_code, 200, followup.text)
        self.assertEqual(followup.json()["domains"], ["crop_health"])
        self.assertEqual(len(self.client.get(f"/api/images/{image_id}/analyses", headers=self.headers()).json()), 2)

    def test_failure_missing_provider_and_unknown_crop_create_tickets(self):
        image_id = self.upload()["image_id"]
        for state in ("failure", "turmeric", "not_visible"):
            self.vision.failure = state == "failure"
            self.vision.result.plant_visible = state != "not_visible"
            answer = self.analyze(image_id, crop="turmeric" if state == "turmeric" else "soybean")["assistant"]
            if state == "not_visible":
                self.assertEqual(answer["safety_status"], "clarification")
                continue
            self.assertEqual(answer["safety_status"], "escalation")
            self.assertTrue(answer["escalation"]["ticket_id"])
            self.assertFalse(answer["evidence"])
        with patch.dict(os.environ, {"GEMINI_API_KEY": ""}), TestClient(create_app(self.service, KEY)) as no_key:
            response = no_key.post(f"/api/images/{image_id}/analyze", headers=self.headers(), json={"crop":"soybean"})
            self.assertEqual(response.status_code, 200, response.text)
            result = response.json()["assistant"]
            self.addCleanup(self.cleanup, "escalation_tickets", UUID(result["escalation"]["ticket_id"]), "ticket_id")
            self.assertEqual(result["photo"]["status"], "vision_unavailable")
            ordinary = no_key.post("/api/assistant", headers=self.headers(), json={"text":"Soybean price in Indore"})
            self.assertEqual(ordinary.json()["outcome"], "answer")

    def test_chemical_safety_and_combined_voice(self):
        image_id = self.upload()["image_id"]
        blocked = self.analyze(image_id, crop="soybean", question="Can I use lal dawa on soybean?")["assistant"]
        self.assertEqual(blocked["safety_status"], "rejected")
        self.assertIsNone(blocked["photo"])
        self.assertTrue(all(not item["facts"] for item in blocked["evidence"]))

        class FakeSTT:
            def transcribe(self, _):
                return Transcription("Is this soybean rust?", "en-IN", 0.98)

        voice = VoiceService(FakeSTT(), None, VoiceSettings())
        with TestClient(create_app(self.service, KEY, voice=voice, image_provider=self.vision)) as client:
            result = client.post(f"/api/voice/ask?image_id={image_id}&playback=false",
                                 headers=dict(self.headers(), **{"Content-Type":"audio/wav"}), content=wav())
            self.assertEqual(result.status_code, 200, result.text)
            self.assertEqual(result.json()["assistant"]["safety_status"], "approved")
            self.assertEqual(result.json()["assistant"]["photo"]["status"], "ready")

    def test_uncertain_observations_and_invisible_plant(self):
        image_id = self.upload()["image_id"]
        self.vision.observe = lambda _: VisionResult(plant_visible=True, observations=[], confidence=0.3)
        answer = self.analyze(image_id, crop="soybean")["assistant"]
        self.assertEqual(answer["photo"]["status"], "uncertain")
        self.assertTrue(answer["escalation"]["ticket_id"])
        self.assertFalse(answer["evidence"])
        self.vision.observe = lambda _: VisionResult(plant_visible=False, observations=[], confidence=0.9)
        answer = self.analyze(image_id, crop="soybean")["assistant"]
        self.assertEqual(answer["outcome"], "clarify")
        self.assertEqual(answer["safety_decisions"][0]["reason"], "retake_photo")
        self.assertIsNone(answer["escalation"])
