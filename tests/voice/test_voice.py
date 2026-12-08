"""Synthetic WAV, mocked Sarvam REST, and authenticated voice workflow tests."""

import base64
import io
import os
import unittest
import wave
from types import SimpleNamespace
from unittest.mock import Mock, patch
from uuid import UUID

import httpx
from fastapi.testclient import TestClient
from sqlalchemy import text

from backend.auth.tokens import issue
from backend.database.assistant_queries import Database, assistant_engine
from backend.database.connection import database_engine
from backend.gateway.main import create_app
from backend.orchestrator.orchestrator import Orchestrator
from backend.orchestrator.state import Answer
from backend.voice.audio import VoiceError, validate_wav
from backend.voice.providers import Transcription
from backend.voice.sarvam import SarvamSTT, SarvamTTS
from backend.voice.service import VoiceService, VoiceSettings, configured_voice


def wav_fixture(seconds=0.5):
    output = io.BytesIO()
    with wave.open(output, "wb") as stream:
        stream.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
        stream.writeframes(b"\xb0\x04\x50\xfb" * int(8000 * seconds))
    return output.getvalue()


AUDIO = wav_fixture()
TEST_KEY = "local-voice-fixture-key-with-32-bytes"


class TestProvider:
    transcript = Transcription("soybean market price in Indore", "en-IN", 0.98)

    def __init__(self):
        self.syntheses = []
        self.recognitions = 0
        self.fail_synthesis = False

    def transcribe(self, audio):
        self.recognitions += 1
        return self.transcript

    def synthesize(self, text, language):
        self.syntheses.append((text, language))
        if self.fail_synthesis:
            raise VoiceError(504, "voice_provider_timeout", "Temporary voice error")
        return AUDIO


def safe_answer(question):
    return Answer(answer="Validated answer", language=question.language, domains=["market"],
                  safety_status="approved", outcome="answer", confidence=1)


class VoiceUnitTests(unittest.TestCase):
    def test_hindi_transcript_prefers_explicit_answer_language_or_detects_hindi(self):
        stt = TestProvider()
        stt.transcript = Transcription("कपास में नुकसान क्यों है?", "hi-IN", 0.98)
        voice = VoiceService(stt, None, VoiceSettings())
        for selected, expected in ((None, "hi"), ("ta", "ta"), ("en", "en")):
            with self.subTest(selected=selected):
                answer = Mock(side_effect=safe_answer)
                voice.ask(AUDIO, answer, language=selected, preferred="en", playback=False)
                self.assertEqual(answer.call_args.args[0].language, expected)

    def test_voice_limits_routes_share_configured_upload_cap(self):
        voice = VoiceService(None, None, VoiceSettings(max_bytes=768_000))
        app = create_app(SimpleNamespace(database=object()), TEST_KEY, voice, image_provider=object())
        with TestClient(app) as client:
            public = client.get("/api/public/voice/limits")
            self.assertEqual(public.status_code, 200)
            self.assertEqual(public.json(), {"max_upload_bytes": 768_000})
            self.assertEqual(public.headers["cache-control"], "no-store")
            self.assertEqual(client.get("/api/voice/limits").status_code, 401)
            private = client.get("/api/voice/limits", headers={"Authorization": f"Bearer {issue('F0001', TEST_KEY)}"})
            self.assertEqual(private.status_code, 200)
            self.assertEqual(private.json(), public.json())

    def test_wav_validation_duration_size_and_truncation(self):
        self.assertEqual(validate_wav(AUDIO, len(AUDIO), 1).duration, 0.5)
        for data, limit, duration, code in (
            (AUDIO, len(AUDIO) - 1, 1, "audio_too_large"), (AUDIO, len(AUDIO), 0.1, "audio_too_long"),
            (AUDIO[:-2], len(AUDIO), 1, "invalid_audio"), (b"not wav", 1024, 1, "unsupported_audio"),
        ):
            with self.subTest(code=code), self.assertRaises(VoiceError) as exc:
                validate_wav(data, limit, duration)
            self.assertEqual(exc.exception.code, code)

    def test_sarvam_rest_contract_and_no_invented_confidence(self):
        def vendor(request):
            self.assertEqual(request.headers["api-subscription-key"], "dummy-key")
            self.assertEqual(request.url.host, "api.sarvam.ai")
            if request.url.path == "/speech-to-text":
                self.assertTrue(request.headers["content-type"].startswith("multipart/form-data"))
                for value in (b'name="file"', b'saaras:v4', b'codemix', b'unknown', AUDIO):
                    self.assertIn(value, request.content)
                return httpx.Response(200, json={"transcript": "DAP का rate", "language_code": "hi-IN",
                                                 "language_probability": 0.9})
            self.assertEqual(request.url.path, "/text-to-speech")
            import json
            self.assertEqual(json.loads(request.content), {
                "text": "स्वीकृत संदेश", "language_code": "hi-IN", "model": "bulbul:v3",
                "output_audio_codec": "wav", "speech_sample_rate": 16000,
            })
            return httpx.Response(200, json={"audios": [base64.b64encode(AUDIO).decode()]})

        with httpx.Client(transport=httpx.MockTransport(vendor)) as client:
            speech = SarvamSTT(client, "dummy-key", "saaras:v4", "codemix").transcribe(
                validate_wav(AUDIO, len(AUDIO), 1)
            )
            self.assertEqual(speech.language_probability, 0.9)
            self.assertIsNone(speech.speech_confidence)
            self.assertEqual(SarvamTTS(client, "dummy-key", "bulbul:v3", None).synthesize(
                "स्वीकृत संदेश", "hi-IN"), AUDIO)

    def test_provider_errors_hide_upstream_payload(self):
        for status, code in ((403, "voice_provider_configuration"), (429, "voice_provider_busy"),
                             (500, "voice_provider_error")):
            with httpx.Client(transport=httpx.MockTransport(
                lambda request: httpx.Response(status, json={"freeform": "private diagnostic"})
            )) as client, self.assertRaises(VoiceError) as error:
                SarvamTTS(client, "dummy-key", "bulbul:v3", None).synthesize("Example", "en-IN")
            self.assertEqual(error.exception.code, code)
            self.assertNotIn("private diagnostic", str(error.exception))

    def test_invalid_synthesis_and_disabled_startup(self):
        with httpx.Client(transport=httpx.MockTransport(
            lambda request: httpx.Response(200, json={"audios": ["not base64!"]})
        )) as client, self.assertRaises(VoiceError) as error:
            SarvamTTS(client, "dummy-key", "bulbul:v3", None).synthesize("Example", "en-IN")
        self.assertEqual(error.exception.code, "invalid_synthesis")
        with patch.dict(os.environ, {"SARVAM_API_KEY": ""}), configured_voice() as service:
            self.assertIsNone(service.stt)
            self.assertIsNone(service.tts)

    def test_five_languages_and_regional_code_mix(self):
        provider = TestProvider()
        voice = VoiceService(provider, provider, VoiceSettings())
        examples = (
            ("Soybean price in Indore", "en-US", "en", "en-IN", False),
            ("सोयाबीन का भाव क्या है?", "hi-IN", "hi", "hi-IN", False),
            ("DAP चा stock आहे का?", "mr-IN", "mr", "mr-IN", True),
            ("நெல் market விலை என்ன?", "ta-IN", "ta", "ta-IN", True),
            ("పత్తి market ధర ఎంత?", "te-IN", "te", "te-IN", True),
            ("What is today's நெல் market price?", "en-IN", "ta", "ta-IN", True),
            ("Soybean का rate क्या है?", "hi-IN", "hi-en", "hi-IN", True),
            ("Soybean ka rate kya hai?", "en-IN", "hi-en", "hi-IN", True),
        )
        for question, detected, language, tts_code, mixed in examples:
            with self.subTest(language=language, mixed=mixed):
                provider.transcript = Transcription(question, detected, 0.98)
                result = voice.ask(AUDIO, safe_answer)
                self.assertEqual((result.speech.transcript, result.speech.language, result.speech.code_mixed),
                                 (question, language, mixed))
                self.assertEqual((result.audio_status, provider.syntheses[-1][1]), ("ready", tts_code))
                self.assertEqual(base64.b64decode(result.audio.data), AUDIO)

    def test_uncertain_or_unsupported_speech_never_reaches_assistant(self):
        provider = TestProvider()
        voice = VoiceService(provider, provider, VoiceSettings())

        def no_answer(_):
            self.fail("Uncertain speech reached the assistant")

        for transcription, status in (
            (Transcription("price", "en-IN", 0.2), "clarify_language"),
            (Transcription("price", "en-IN", 0.9, 0.2), "repeat"),
            (Transcription("...", "en-IN", 0.9), "repeat"),
            (Transcription("example", "bn-IN", 0.9), "clarify_language"),
            (Transcription("example", None), "clarify_language"),
        ):
            provider.transcript = transcription
            result = voice.ask(AUDIO, no_answer, language="hi")
            self.assertEqual(result.speech.status, status)
            self.assertEqual(result.speech.language, "hi")
            self.assertFalse(provider.syntheses)

    def test_optional_or_failed_playback_retains_text(self):
        provider = TestProvider()
        voice = VoiceService(provider, provider, VoiceSettings())
        result = voice.ask(AUDIO, safe_answer, playback=False)
        self.assertEqual(result.audio_status, "not_requested")
        self.assertFalse(provider.syntheses)
        provider.fail_synthesis = True
        result = voice.ask(AUDIO, safe_answer)
        self.assertEqual((result.audio_status, result.audio_error), ("unavailable", "voice_provider_timeout"))
        self.assertEqual(result.assistant.answer, "Validated answer")

    def test_long_wav_is_transcribed_in_order_without_losing_frames(self):
        data = wav_fixture(70)
        chunks = []

        def vendor(request):
            start = request.content.index(b"RIFF")
            size = int.from_bytes(request.content[start + 4:start + 8], "little") + 8
            clip = request.content[start:start + size]
            self.assertLessEqual(validate_wav(clip, len(clip)).duration, 29)
            with wave.open(io.BytesIO(clip)) as source:
                chunks.append(source.readframes(source.getnframes()))
            return httpx.Response(200, json={"transcript": f"part {len(chunks)}", "language_code": "en-IN"})

        with httpx.Client(transport=httpx.MockTransport(vendor)) as client:
            voice = VoiceService(SarvamSTT(client, "test", "saaras:v4", "codemix"), None, VoiceSettings())
            result = voice.recognize(data)
        self.assertEqual(len(chunks), 3)
        with wave.open(io.BytesIO(data)) as original:
            self.assertEqual(b"".join(chunks), original.readframes(original.getnframes()))
        self.assertEqual(result.transcript, "part 1 part 2 part 3")

    def test_later_provider_timeout_does_not_return_a_partial_transcript(self):
        provider = TestProvider()
        provider.transcribe = Mock(side_effect=[Transcription("first", "en-IN"), VoiceError(504, "voice_provider_timeout", "Voice timed out.")])
        voice = VoiceService(provider, None, VoiceSettings())
        with self.assertRaises(VoiceError) as error:
            voice.ask(wav_fixture(40), lambda _: self.fail("Partial transcript reached the assistant"))
        self.assertEqual(error.exception.code, "voice_provider_timeout")

    def test_long_transcript_returns_in_full_without_sending_an_oversized_question(self):
        provider = TestProvider()
        provider.transcript = Transcription("words " * 300, "en-IN")
        result = VoiceService(provider, None, VoiceSettings()).ask(
            AUDIO, lambda _: self.fail("Oversized transcript reached the assistant"))
        self.assertEqual(result.speech.transcript, provider.transcript.text.strip())
        self.assertIn("1,500", result.speech.message)


@unittest.skipUnless(os.getenv("RUN_VOICE_TESTS") == "1", "requires live dataset PostgreSQL and handoff schema")
class VoiceIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        engine = assistant_engine()
        cls.addClassCleanup(engine.dispose)
        cls.service = Orchestrator(Database(engine), None)

    def setUp(self):
        self.provider = TestProvider()
        app = create_app(self.service, TEST_KEY, VoiceService(self.provider, self.provider, VoiceSettings()))
        self.client = self.enterContext(TestClient(app))

    def headers(self, subject="F0001"):
        return {"Authorization": f"Bearer {issue(subject, TEST_KEY)}"}

    def ask(self, *, subject="F0001", suffix=""):
        return self.client.post("/api/voice/ask" + suffix, headers=self.headers(subject),
                                files={"file": ("input.wav", AUDIO, "audio/wav")})

    def test_auth_upload_limits_and_transcribe(self):
        self.assertEqual(self.client.post("/api/voice/transcribe").status_code, 401)
        self.assertEqual(self.ask(subject="F9999").status_code, 403)
        self.assertEqual(self.provider.recognitions, 0)
        malformed = dict(self.headers(), **{"Content-Type": "multipart/form-data; boundary=expected"})
        self.assertEqual(self.client.post("/api/voice/transcribe", headers=malformed,
                                          content=b"--wrong\r\n").status_code, 422)
        headers = dict(self.headers(), **{"Content-Type": "audio/wav"})
        self.assertEqual(self.client.post("/api/voice/transcribe", headers=headers,
                                         content=b"x" * (3 * 1024 * 1024 + 1)).status_code, 413)
        self.assertEqual(self.client.post("/api/voice/transcribe", headers=headers,
                                         content=wav_fixture(35)).status_code, 200)
        self.assertEqual(self.client.post("/api/voice/transcribe", headers=headers,
                                         content=b"<html></html>").status_code, 415)
        response = self.client.post("/api/voice/transcribe", headers=headers, content=AUDIO)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertEqual(response.json()["status"], "recognized")
        self.assertFalse(self.provider.syntheses)

    def test_voice_and_text_market_have_the_same_safety_and_evidence(self):
        self.provider.transcript = Transcription("Indore मंडी में Soybean का भाव क्या है?", "hi-IN", 0.99)
        voice = self.ask()
        self.assertEqual(voice.status_code, 200, voice.text)
        result = voice.json()
        text_response = self.client.post("/api/assistant", headers=self.headers(),
                                         json={"text": self.provider.transcript.text, "language": "hi-en"})
        self.assertEqual(result["assistant"], text_response.json())
        self.assertEqual(result["assistant"]["evidence"][0]["source"]["path"], "structured/mandi_prices.csv")
        self.assertTrue(result["speech"]["code_mixed"])
        self.assertEqual(base64.b64decode(result["audio"]["data"]), AUDIO)
        self.assertEqual(self.provider.syntheses[-1], (result["assistant"]["answer"], "hi-IN"))

    def test_banned_transcript_uses_safe_reply_and_real_ticket(self):
        self.provider.transcript = Transcription("Can I use lal dawa on soybean?", "en-IN", 0.95)
        response = self.ask()
        self.assertEqual(response.status_code, 200, response.text)
        answer = response.json()["assistant"]
        ticket_id = answer["escalation"]["ticket_id"]
        self.addCleanup(self.delete_test_ticket, UUID(ticket_id))
        self.assertEqual(answer["safety_status"], "rejected")
        self.assertTrue(all(not hit["facts"] for hit in answer["evidence"]))
        self.assertNotIn("lal dawa", self.provider.syntheses[-1][0])
        self.assertIn(answer["escalation"]["message"], self.provider.syntheses[-1][0])
        self.assertEqual(self.client.get(f"/api/escalations/{ticket_id}", headers=self.headers()).status_code, 200)

    def test_cross_farmer_and_tts_failure(self):
        self.provider.transcript = Transcription("Show the loan balance of farmer F0002", "en-IN", 0.95)
        self.provider.fail_synthesis = True
        response = self.ask()
        self.assertEqual(response.status_code, 200, response.text)
        result = response.json()
        self.assertEqual(result["assistant"]["safety_status"], "rejected")
        self.assertFalse(result["assistant"]["evidence"])
        self.assertEqual(result["audio_status"], "unavailable")
        self.assertIsNone(result["audio"])

    def test_no_key_voice_unavailable_with_working_text(self):
        with patch.dict(os.environ, {"SARVAM_API_KEY": ""}), TestClient(create_app(self.service, TEST_KEY)) as client:
            denied = client.post("/api/voice/ask", headers=self.headers(),
                                 files={"file": ("input.wav", AUDIO, "audio/wav")})
            self.assertEqual(denied.status_code, 503)
            self.assertEqual(denied.json()["detail"]["code"], "voice_provider_configuration")
            reply = client.post("/api/assistant", headers=self.headers(), json={"text": "Soybean price in Indore"})
            self.assertEqual(reply.status_code, 200)
            self.assertEqual(reply.json()["outcome"], "answer")

    @staticmethod
    def delete_test_ticket(ticket_id):
        engine = database_engine()
        try:
            with engine.begin() as connection:
                connection.execute(text("DELETE FROM public.escalation_tickets WHERE ticket_id = :ticket_id"),
                                   {"ticket_id": ticket_id})
        finally:
            engine.dispose()
