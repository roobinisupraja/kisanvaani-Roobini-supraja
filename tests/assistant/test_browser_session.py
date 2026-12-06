"""Exercise real JWT verification and cookie handling without external services."""

from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from secrets import token_hex
from types import SimpleNamespace
import unittest

import jwt
from fastapi.testclient import TestClient

from backend.auth.browser import SESSION_COOKIE
from backend.auth.tokens import AUDIENCE, ISSUER, issue
from backend.database.assistant_queries import ScopeDenied
from backend.gateway.main import create_app
from backend.orchestrator.state import Actor


class ProfileDatabase:
    @contextmanager
    def session(self, subject):
        role = {"F0001": "farmer", "S101": "expert"}.get(subject)
        if role is None:
            raise ScopeDenied
        actor = Actor(subject=subject, role=role, district="Indore")
        yield SimpleNamespace(rows=lambda *args, **kwargs: [{"name": "Test Account"}]), actor


class BrowserSessionTests(unittest.TestCase):
    def setUp(self):
        self.key = token_hex(32)
        app = create_app(service=SimpleNamespace(database=ProfileDatabase()), key=self.key,
                         voice=object(), image_provider=object())
        self.client = self.enterContext(TestClient(app, base_url="https://testserver"))

    def bearer(self, subject):
        return {"Authorization": "Bearer " + issue(subject, self.key)}

    def test_valid_session_refresh_writes_and_sign_out(self):
        self.assertEqual(self.client.get("/api/session").status_code, 401)
        self.assertEqual(self.client.get("/api/escalations").status_code, 401)
        self.assertEqual(self.client.post("/api/session", headers={"Authorization": "Bearer invalid"}).status_code, 401)
        self.assertIsNone(self.client.cookies.get(SESSION_COOKIE))
        start = self.client.post("/api/session", headers=self.bearer("F0001"))
        self.assertEqual(start.status_code, 200)
        self.assertEqual(start.json()["role"], "farmer")
        for attribute in ("Secure", "HttpOnly", "SameSite=lax", "Path=/"):
            self.assertIn(attribute, start.headers["set-cookie"])
        self.assertNotIn("Domain=", start.headers["set-cookie"])
        self.assertEqual(self.client.get("/api/session").json(), start.json())
        self.assertEqual(self.client.post("/api/assistant", json={"text": "Price?"}).status_code, 403)
        self.assertEqual(self.client.delete("/api/session").status_code, 403)
        self.assertEqual(self.client.delete("/api/session", headers={
            "X-KisanVaani-Session": "1", "Sec-Fetch-Site": "same-site"
        }).status_code, 403)
        end = self.client.delete("/api/session", headers={"X-KisanVaani-Session": "1"})
        self.assertEqual(end.status_code, 204)
        self.assertEqual(self.client.get("/api/session").status_code, 401)

    def test_guest_image_upload_is_separate_from_account_images(self):
        header = {"X-KisanVaani-Session": "1"}
        fixture = Path("data/kisanvaani-data-pack/images/quality_tests/leaf_clear_synthetic.jpg")
        payload = {"file": ("leaf.jpg", fixture.read_bytes(), "image/jpeg")}
        self.assertEqual(self.client.post("/api/public/images", files=payload).status_code, 403)
        upload = self.client.post("/api/public/images", files=payload, headers=header)
        self.assertEqual(upload.status_code, 201)
        image_id = upload.json()["image_id"]
        self.assertEqual(self.client.get(f"/api/public/images/{image_id}").status_code, 200)
        self.assertEqual(self.client.get(f"/api/images/{image_id}").status_code, 401)
        self.assertEqual(self.client.get("/api/escalations").status_code, 401)
        self.assertIsNone(self.client.cookies.get(SESSION_COOKIE))
        self.client.cookies.clear()
        self.assertEqual(self.client.get(f"/api/public/images/{image_id}").status_code, 404)
        self.assertEqual(self.client.get("/api/public/images").json(), [])

    def test_expert_scope_and_invalid_explicit_bearer(self):
        self.assertEqual(self.client.get("/api/session", headers=self.bearer("S101")).json()["role"], "expert")
        self.assertEqual(self.client.post("/api/session", headers=self.bearer("S101")).status_code, 200)
        self.assertEqual(self.client.get("/api/dashboard").status_code, 403)
        self.assertEqual(self.client.get("/api/session", headers={"Authorization": "Bearer invalid"}).status_code, 401)
        self.assertEqual(self.client.post("/api/session", headers=self.bearer("S999")).status_code, 403)
        self.assertEqual(self.client.get("/api/session").json()["role"], "expert")

    def test_expired_or_invalid_cookie_is_rejected_and_cleared(self):
        now = datetime.now(timezone.utc)
        expired = jwt.encode({"sub": "F0001", "iss": ISSUER, "aud": AUDIENCE,
                              "iat": now - timedelta(minutes=5), "exp": now - timedelta(minutes=1)},
                             self.key, algorithm="HS256")
        wrong_signature = issue("F0001", token_hex(32))
        for token, code in ((expired, "session_expired"), (wrong_signature, "session_invalid")):
            with self.subTest(code=code):
                self.client.cookies.set(SESSION_COOKIE, token, domain="testserver.local")
                result = self.client.get("/api/session")
                self.assertEqual(result.status_code, 401)
                self.assertEqual(result.json()["detail"]["code"], code)
                self.assertIn("Max-Age=0", result.headers["set-cookie"])
                self.assertIsNone(self.client.cookies.get(SESSION_COOKIE))

