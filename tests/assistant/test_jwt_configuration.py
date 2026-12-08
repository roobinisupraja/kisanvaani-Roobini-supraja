"""Exercise the gateway lifespan with a temporary root environment file."""

import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.auth.tokens import issue, signing_key, verify
from backend.gateway.main import create_app


class JWTConfigurationTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.env_file = Path(directory) / ".env"
        self.enterContext(patch("backend.auth.tokens.ROOT_ENV_FILE", self.env_file))

    def app(self):
        return create_app(service=SimpleNamespace(database=object()), voice=object(), image_provider=object())

    def test_missing_key_stops_startup(self):
        with patch.dict(os.environ, clear=True):
            with self.assertRaisesRegex(RuntimeError, r"JWT_SECRET_KEY is missing.*root \.env"):
                with TestClient(self.app()):
                    self.fail("Startup accepted a missing key")

    def test_short_key_stops_startup(self):
        self.env_file.write_text("JWT_SECRET_KEY=short\n", encoding="utf-8")
        with patch.dict(os.environ, clear=True):
            with self.assertRaisesRegex(RuntimeError, r"JWT_SECRET_KEY is shorter than 32.*root \.env"):
                with TestClient(self.app()):
                    self.fail("Startup accepted a short key")

    def test_token_survives_restart_with_same_file(self):
        config = f"JWT_SECRET_KEY={'é' * 16}\n"
        self.env_file.write_text(config, encoding="utf-8")
        first_app = self.app()
        with patch.dict(os.environ, clear=True), TestClient(first_app) as client:
            self.assertEqual(client.get("/healthz").status_code, 200)
            token = issue("F0001", signing_key())
            self.assertEqual(verify(token, first_app.state.key), "F0001")

        second_app = self.app()
        with patch.dict(os.environ, clear=True), TestClient(second_app) as client:
            self.assertEqual(client.get("/healthz").status_code, 200)
            self.assertEqual(verify(token, second_app.state.key), "F0001")

        self.assertEqual(self.env_file.read_text(encoding="utf-8"), config)

    def test_process_key_takes_precedence(self):
        self.env_file.write_text("JWT_SECRET_KEY=short\n", encoding="utf-8")
        with patch.dict(os.environ, {"JWT_SECRET_KEY": "a" * 32}, clear=True):
            self.assertEqual(signing_key(), "a" * 32)
