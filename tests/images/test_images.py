"""Deterministic quality tests and live owner-scoped photo workflow tests."""

import base64
import io
import json
import os
import unittest
import wave
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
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
from backend.images.service import CropImages, ImageSettings
from backend.orchestrator.orchestrator import Orchestrator
from backend.rag.retriever import Citation, Evidence as RetrievedEvidence
from backend.safety.evidence_validator import knowledge_manifest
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


def gemini_output(result):
    return {"status": "completed", "steps": [
        {"type": "thought"},
        {"type": "model_output", "content": [{"type": "text", "text": json.dumps(result)}]},
    ]}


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
            self.assertEqual(base64.b64decode(body["input"][1]["data"], validate=True), CLEAR)
            self.assertEqual(body["response_format"]["mime_type"], "application/json")
            return httpx.Response(200, json=gemini_output(valid))

        with httpx.Client(transport=httpx.MockTransport(transport)) as client:
            provider = GeminiVision(client, "fake-key", "gemini-3.5-flash-lite")
            self.assertEqual(provider.observe(CLEAR).observations[0].part, "leaf")
            valid["dosage"] = "malicious free text"
            with self.assertRaises(VisionFailure):
                provider.observe(CLEAR)
        with patch.dict(os.environ, {"GEMINI_API_KEY": ""}), configured_provider() as provider:
            self.assertIsNone(provider)

    def test_public_photo_recovers_from_503_and_sends_observations_to_retriever(self):
        replies = iter([
            httpx.Response(503, text="provider unavailable"),
            httpx.Response(200, json=gemini_output(FakeVision().result.model_dump(mode="json"))),
        ])
        transport = Mock(side_effect=lambda request: next(replies))
        query = SimpleNamespace(rows=lambda *args, **kwargs: [])
        db = SimpleNamespace(public_session=lambda: nullcontext(query))
        retriever = Mock()
        retriever.retrieve.return_value = []
        service = Orchestrator(db, retriever)
        with httpx.Client(transport=httpx.MockTransport(transport)) as http:
            provider = GeminiVision(http, "fake-key", "gemini-3.5-flash-lite")
            app = create_app(service, KEY, voice=object(), image_provider=provider)
            with TestClient(app, base_url="https://testserver") as client:
                headers = {"x-kisanvaani-session": "1", "content-type": "image/jpeg"}
                bad_upload = client.post("/api/public/images", content=b"invalid image", headers=headers)
                self.assertEqual(bad_upload.status_code, 415)
                transport.assert_not_called()
                upload = client.post("/api/public/images", content=CLEAR, headers=headers)
                self.assertEqual(upload.status_code, 201)
                image_id = upload.json()["image_id"]
                with patch("backend.images.provider.sleep") as delay, patch("backend.images.provider.uniform", return_value=0), self.assertLogs("uvicorn.error.vision"):
                    result = client.post(f"/api/public/images/{image_id}/analyze", json={"crop": "soybean"},
                                         headers={"x-kisanvaani-session": "1"})
        self.assertEqual(transport.call_count, 2)
        delay.assert_called_once_with(0.5)
        self.assertEqual(result.status_code, 200)
        answer = result.json()["assistant"]
        self.assertEqual(answer["photo"]["status"], "ready")
        self.assertEqual(answer["photo"]["vision"]["observations"][0]["symptom"], "powdery_surface")
        retriever.retrieve.assert_called_once()
        args, kwargs = retriever.retrieve.call_args
        self.assertIn("soybean Rust signs Powder visible on a leaf.", args[0])
        self.assertEqual(kwargs["crop"], "soybean")
        self.assertEqual(answer["outcome"], "escalate")
        self.assertEqual(answer["safety_decisions"][0]["reason"], "photo_guidance_unavailable")

    def test_vision_failures_escalate_and_log_without_provider_data(self):
        for failure, expected_calls, category in (
            (httpx.Response(503, text="private-provider-data"), 3, "temporary"),
            (httpx.Response(429, headers={"Retry-After": "120"}), 1, "rate_limited"),
            (httpx.Response(401, text="private-provider-data"), 1, "configuration"),
            (httpx.Response(400, json={"error": {"details": [{"reason": "API_KEY_INVALID"}]}}), 1, "configuration"),
            (httpx.Response(400, text="private-provider-data"), 1, "request_rejected"),
            (httpx.ReadTimeout("private-provider-data"), 3, "timeout"),
            (httpx.Response(200, text="private-provider-data"), 1, "invalid_response"),
            (httpx.Response(200, json=gemini_output({"private-provider-data": True})), 1, "invalid_response"),
            (httpx.Response(200, json={"status": "completed", "steps": []}), 1, "invalid_response"),
        ):
            transport = Mock(side_effect=failure) if isinstance(failure, Exception) else Mock(return_value=failure)
            with self.subTest(category=category), httpx.Client(transport=httpx.MockTransport(transport)) as http:
                provider = GeminiVision(http, "private-key", "gemini-3.5-flash-lite")
                images = CropImages(None, provider, ImageSettings())
                with patch("backend.images.provider.sleep"), self.assertLogs("uvicorn.error.vision", "DEBUG") as log:
                    photo = images._observe({"quality": {"status": "pass"}, "jpeg": CLEAR}, "maize")
                self.assertEqual(photo.status, "vision_failed")
                self.assertEqual(photo.failure_category, category)
                self.assertIsNone(photo.vision)
                self.assertEqual(transport.call_count, expected_calls)
                logs = "\n".join(log.output)
                self.assertIn(f"category={category}", logs)
                self.assertIn(f"attempt={expected_calls}", logs)
                self.assertIn("traceback (most recent call last)", logs)
                self.assertNotIn("private-provider-data", logs)
                self.assertNotIn("private-key", logs)

    def test_backoff_for_multiple_transient_failures_and_retry_after(self):
        for failures, delays in (
            ([httpx.ConnectError("temporary"), httpx.Response(502)], [0.6, 1.1]),
            ([httpx.Response(429, headers={"Retry-After": "3"})], [3.1]),
        ):
            transport = Mock(side_effect=[*failures, httpx.Response(
                200, json=gemini_output(FakeVision().result.model_dump(mode="json")))])
            with httpx.Client(transport=httpx.MockTransport(transport)) as http:
                with patch("backend.images.provider.sleep") as delay, patch("backend.images.provider.uniform", return_value=0.1):
                    result = GeminiVision(http, "fake-key", "gemini-3.5-flash-lite").observe(CLEAR)
            self.assertTrue(result.plant_visible)
            self.assertEqual([call.args[0] for call in delay.call_args_list], delays)

    def test_retrieval_failure_keeps_observations_in_result_and_history(self):
        query = SimpleNamespace(rows=lambda *args, **kwargs: [])
        database = SimpleNamespace(public_session=lambda: nullcontext(query))
        retriever = Mock()
        retriever.retrieve.side_effect = RuntimeError("private retrieval details")
        service = Orchestrator(database, retriever)
        app = create_app(service, KEY, voice=object(), image_provider=FakeVision())
        headers = {"x-kisanvaani-session": "1"}
        with TestClient(app, base_url="https://testserver") as client:
            upload = client.post("/api/public/images", content=CLEAR,
                                 headers={**headers, "content-type": "image/jpeg"})
            self.assertEqual(upload.status_code, 201)
            path = f"/api/public/images/{upload.json()['image_id']}"
            with self.assertLogs("uvicorn.error.crop_health") as log:
                response = client.post(path + "/analyze", headers=headers, json={"crop": "soybean"})
            self.assertEqual(response.status_code, 200)
            answer = response.json()["assistant"]
            self.assertEqual(answer["outcome"], "escalate")
            self.assertEqual(answer["safety_decisions"][0]["reason"], "photo_retrieval_failed")
            self.assertEqual(answer["photo"]["status"], "ready")
            self.assertTrue(answer["photo"]["vision"]["observations"])
            self.assertEqual(client.get(path + "/analyses").json()[0]["assistant"], answer)
            self.assertNotIn("private retrieval details", "\n".join(log.output))

    def test_advisory_matches_reviewed_signs_and_filters_synthetic_retrieval(self):
        doc = knowledge_manifest()["KB-CROP-COT-EN"]

        def hit(section, score, **changes):
            fields = dict(path=doc.path, filename=doc.filename, document_id=doc.doc_id, title=doc.title,
                          page=None, section=section, version=doc.version, language="en",
                          effective_from=str(doc.effective_from), method="docx", active=True)
            return RetrievedEvidence("Synthetic fictional product and dose", Citation(**(fields | changes)), score)

        vision = FakeVision()
        vision.result.observations = [Observation(part="fruit", symptom="holes", severity="minor", affected_areas=2),
                                      Observation(part="leaf", symptom="browning")]
        retriever = Mock()
        retriever.retrieve.return_value = [
            hit("2. Whitefly", 0.99), hit("3. Spraying rules", 0.98),
            hit("1. Pink bollworm", 0.97, version=999), hit("1. Pink bollworm", 0.9),
            hit("1. Pink bollworm", 0.85),
        ]
        database = SimpleNamespace(public_session=lambda: nullcontext(SimpleNamespace(rows=lambda *args: [])))
        app = create_app(Orchestrator(database, retriever), KEY, voice=object(), image_provider=vision)
        headers = {"x-kisanvaani-session": "1"}
        with TestClient(app, base_url="https://testserver") as client:
            upload = client.post("/api/public/images", headers={**headers, "content-type": "image/jpeg"}, content=CLEAR)
            path = f"/api/public/images/{upload.json()['image_id']}/analyze"

            def analyze(crop):
                return client.post(path, headers=headers, json={"crop": crop}).json()["assistant"]

            cotton = analyze("cotton")
            advisory = cotton["photo_advisory"]
            self.assertEqual(advisory["evidence_status"], "limited")
            self.assertEqual(cotton["outcome"], "escalate")
            self.assertEqual(cotton["confidence"], 0)
            self.assertEqual(len(advisory["explanations"]), 1)
            match = advisory["explanations"][0]
            self.assertEqual(match["title"], "Pink bollworm")
            self.assertEqual(match["provenance"], "synthetic_training")
            self.assertEqual(match["source"]["path"], doc.path)
            self.assertEqual(match["source"]["section"], "1. Pink bollworm")
            self.assertEqual(match["source"]["version"], doc.version)
            self.assertEqual(match["publisher"], doc.publisher)
            self.assertEqual(match["category"], "pest")
            self.assertIn("Holes alone cannot distinguish the cause.", match["rationale"])
            self.assertIn("Holes on the fruit or boll.", match["matching_signs"])
            self.assertIn("Twisted flowers.", match["unverified_signs"])
            self.assertTrue(any("already open" in step for step in advisory["inspection_steps"]))
            self.assertNotIn("fictional product and dose", json.dumps(cotton))
            vision.result.observations.append(Observation(part="leaf", symptom="visible_insects"))
            self.assertIn("do not clearly favour", analyze("cotton")["photo_advisory"]["comparison"])
            vision.result.observations.append(Observation(part="flower", symptom="twisting"))
            compared = analyze("cotton")["photo_advisory"]
            self.assertEqual([item["title"] for item in compared["explanations"]], ["Pink bollworm", "Whitefly"])
            self.assertIn("Pink bollworm overlaps with more", compared["comparison"])
            retriever.retrieve.return_value = [hit("1. Pink bollworm", 0.79)]
            weak = analyze("cotton")
            self.assertEqual(weak["photo_advisory"]["evidence_status"], "expert_review")
            self.assertEqual(weak["photo_advisory"]["explanations"], [])
            self.assertEqual(weak["photo_advisory"]["evidence_gap"], "no_applicable_source")
            retriever.retrieve.reset_mock()
            unsupported = analyze("maize")
            self.assertEqual(unsupported["photo_advisory"]["evidence_status"], "expert_review")
            self.assertEqual(unsupported["photo_advisory"]["follow_up_questions"], [])
            self.assertEqual(unsupported["photo_advisory"]["evidence_gap"], "unsupported_crop")
            self.assertTrue(unsupported["photo_advisory"]["inspection_steps"])
            retriever.retrieve.assert_not_called()

    def test_localized_photo_sections_and_follow_up_preserve_citation_metadata(self):
        vision = FakeVision()
        vision.result.observations = [Observation(part="fruit", symptom="holes")]
        doc = knowledge_manifest()["KB-CROP-COT-EN"]
        citation = Citation(doc.path, doc.filename, doc.doc_id, doc.title, None, "1. Pink bollworm",
                            doc.version, "en", str(doc.effective_from), "docx", True)
        retriever = Mock()
        retriever.retrieve.return_value = [RetrievedEvidence("Training fixture", citation, 0.89)]
        database = SimpleNamespace(public_session=lambda: nullcontext(SimpleNamespace(rows=lambda *args: [])))
        app = create_app(Orchestrator(database, retriever), KEY, voice=object(), image_provider=vision)
        headers = {"x-kisanvaani-session": "1"}
        with TestClient(app, base_url="https://testserver") as client:
            upload = client.post("/api/public/images", headers={**headers, "content-type": "image/jpeg"}, content=CLEAR)
            path = f"/api/public/images/{upload.json()['image_id']}/analyze"

            def analyze(question, language=None):
                result = client.post(path, headers=headers, json={"crop": "cotton", "question": question, "language": language})
                self.assertEqual(result.status_code, 200)
                return result.json()

            hindi = analyze("कपास के टिंडों में छेद क्यों हैं?")
            answer = hindi["assistant"]
            self.assertEqual(answer["language"], "hi")
            advisory = answer["photo_advisory"]
            explanation = advisory["explanations"][0]
            self.assertEqual(explanation["title"], "गुलाबी सुंडी")
            self.assertIn("वजह तय नहीं होती", explanation["rationale"])
            self.assertEqual(explanation["source"]["section"], citation.section)
            self.assertEqual(explanation["source"]["record"], doc.doc_id)
            self.assertIn("तस्वीर", advisory["inspection_steps"][0])
            self.assertEqual(advisory["follow_up_questions"][0]["options"][0]["label"], "हरे टिंडे")
            follow = client.post(path, headers=headers, json={"follow_up": {"analysis_id": hindi["analysis_id"],
                                 "answers": [{"question_id": "cotton_flowers", "choices": ["yes"]}]}}).json()["assistant"]
            self.assertEqual(follow["language"], "hi")
            self.assertEqual(follow["photo_advisory"]["explanations"][0]["reported_signs"], ["मुड़े हुए फूल।"])
            self.assertEqual(analyze("பருத்திச் செடியில் ஏன் துளைகள் உள்ளன?")["assistant"]["language"], "ta")
            english = analyze("कपास पर छेद क्यों हैं?", "en")["assistant"]
            self.assertEqual(english["language"], "en")
            self.assertEqual(english["photo_advisory"]["explanations"][0]["title"], "Pink bollworm")
            mixed = analyze("Cotton ke bolls mein holes hain kya?")["assistant"]
            self.assertEqual(mixed["language"], "hi-en")
            self.assertEqual(mixed["photo_advisory"]["explanations"][0]["title"], "गुलाबी सुंडी")

    def test_farmer_follow_up_reuses_saved_observations_and_requires_a_citation(self):
        vision = FakeVision()
        vision.result.observations = [Observation(part="leaf", symptom="holes")]
        doc = knowledge_manifest()["KB-CROP-COT-EN"]
        citation = Citation(doc.path, doc.filename, doc.doc_id, doc.title, None, "1. Pink bollworm",
                            doc.version, "en", str(doc.effective_from), "docx", True)
        retriever = Mock()
        retriever.retrieve.return_value = [RetrievedEvidence("Synthetic fixture", citation, 0.89)]
        database = SimpleNamespace(public_session=lambda: nullcontext(SimpleNamespace(rows=lambda *args: [])))
        app = create_app(Orchestrator(database, retriever), KEY, voice=object(), image_provider=vision)
        headers = {"x-kisanvaani-session": "1"}
        with TestClient(app, base_url="https://testserver") as client:
            upload = client.post("/api/public/images", headers={**headers, "content-type": "image/jpeg"}, content=CLEAR)
            image_path = f"/api/public/images/{upload.json()['image_id']}"
            parent = client.post(image_path + "/analyze", headers=headers, json={"crop": "cotton"}).json()
            initial = parent["assistant"]
            self.assertEqual(initial["photo_advisory"]["explanations"], [])
            self.assertEqual(initial["photo_advisory"]["evidence_gap"], "no_matching_signs")
            self.assertEqual([item["id"] for item in initial["photo_advisory"]["follow_up_questions"]],
                             ["cotton_holes", "cotton_flowers", "cotton_larvae", "distribution"])

            def follow(choices):
                return client.post(image_path + "/analyze", headers=headers, json={
                    "crop": "maize", "follow_up": {"analysis_id": parent["analysis_id"], "answers": [
                        {"question_id": "cotton_holes", "choices": choices},
                        {"question_id": "cotton_flowers", "choices": ["no"]},
                    ]},
                })

            self.assertEqual(follow(["not_sure", "bolls"]).status_code, 422)
            unknown = follow(["not_sure"]).json()["assistant"]
            self.assertEqual(unknown["outcome"], "escalate")
            self.assertFalse(unknown["photo_advisory"]["explanations"])
            self.assertFalse(unknown["photo_advisory"]["follow_up_questions"])
            retriever.retrieve.assert_not_called()

            supported = follow(["bolls", "leaves"]).json()["assistant"]
            self.assertEqual(supported["photo"]["vision"], initial["photo"]["vision"])
            self.assertEqual(supported["photo"]["crop"], "cotton")
            self.assertEqual(supported["outcome"], "escalate")
            match = supported["photo_advisory"]["explanations"][0]
            self.assertEqual(match["reported_signs"], ["Holes on the fruit or boll."])
            self.assertEqual(match["matching_signs"], [])
            self.assertEqual(match["reported_absent_signs"], ["Twisted flowers."])
            self.assertNotIn("Twisted flowers.", match["unverified_signs"])
            self.assertEqual(match["source"]["section"], citation.section)
            self.assertIn("Holes on the fruit or boll.", retriever.retrieve.call_args.args[0])
            retriever.retrieve.return_value = [RetrievedEvidence("Below threshold", citation, 0.79)]
            self.assertFalse(follow(["bolls"]).json()["assistant"]["photo_advisory"]["explanations"])
            self.assertEqual(vision.calls, 1)
            self.assertEqual(len(client.get(image_path + "/analyses").json()), 4)
            other = client.post("/api/public/images", headers={**headers, "content-type": "image/jpeg"}, content=CLEAR)
            cross_image = client.post(f"/api/public/images/{other.json()['image_id']}/analyze", headers=headers, json={
                "follow_up": {"analysis_id": parent["analysis_id"],
                              "answers": [{"question_id": "cotton_holes", "choices": ["bolls"]}]},
            })
            self.assertEqual(cross_image.status_code, 404)
            vision.result.confidence = 0.2
            vision.result.observations = [Observation(part="fruit", symptom="holes")]
            retriever.retrieve.reset_mock()
            uncertain = client.post(image_path + "/analyze", headers=headers, json={"crop": "cotton"}).json()
            self.assertEqual(uncertain["assistant"]["photo"]["status"], "uncertain")
            self.assertTrue(uncertain["assistant"]["photo_advisory"]["follow_up_questions"])
            self.assertFalse(uncertain["assistant"]["photo_advisory"]["explanations"])
            retriever.retrieve.assert_not_called()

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
        self.assertEqual(answer["safety_decisions"][0]["code"], "ESCALATION_REQUIRED")
        self.assertEqual(answer["photo"]["vision"]["observations"][0]["part"], "leaf")
        self.assertTrue(all(hit["source"]["path"].endswith("soybean_guide_hi.pdf")
                            for hit in answer["photo_advisory"]["explanations"]))
        followup = self.client.post("/api/assistant", headers=self.headers(),
                                   json={"text": "Is this soybean rust?", "image_id": image_id})
        self.assertEqual(followup.status_code, 200, followup.text)
        self.assertEqual(followup.json()["domains"], ["crop_health"])
        ticket = (followup.json().get("escalation") or {}).get("ticket_id")
        if ticket:
            self.addCleanup(self.cleanup, "escalation_tickets", UUID(ticket), "ticket_id")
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
            self.assertEqual(result.json()["assistant"]["safety_status"], "escalation")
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
