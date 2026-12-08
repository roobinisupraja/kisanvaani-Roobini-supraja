"""Verify short-lived, signed local assistant identities."""

import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import jwt
from dotenv import load_dotenv

ISSUER = "kisanvaani"
AUDIENCE = "kisanvaani-assistant"
ROOT_ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


def signing_key() -> str:
    load_dotenv(ROOT_ENV_FILE, override=False, interpolate=False, encoding="utf-8-sig")
    key = os.getenv("JWT_SECRET_KEY", "")
    if not key:
        raise RuntimeError(
            "JWT_SECRET_KEY is missing or empty. Set a persistent random secret of at least "
            "32 UTF-8 bytes in the project root .env file or deployment environment. "
            "An existing process variable takes precedence over .env."
        )
    if len(key.encode()) < 32:
        raise RuntimeError(
            "JWT_SECRET_KEY is shorter than 32 UTF-8 bytes. Set a persistent random secret "
            "of at least 32 UTF-8 bytes in the project root .env file or deployment environment. "
            "An existing process variable takes precedence over .env."
        )
    return key


def verify(token: str, key: str) -> str:
    payload = jwt.decode(token, key, algorithms=["HS256"], issuer=ISSUER, audience=AUDIENCE,
                         options={"require": ["sub", "exp", "iat", "iss", "aud"]})
    subject = payload["sub"]
    if not re.fullmatch(r"F\d{4}|S\d{3}", subject):
        raise jwt.InvalidTokenError("Unknown subject format")
    return subject


def issue(subject: str, key: str, minutes: int = 15) -> str:
    if not re.fullmatch(r"F\d{4}|S\d{3}", subject) or not 1 <= minutes <= 60:
        raise ValueError("Provide a dataset subject and a token lifetime of 1 to 60 minutes")
    now = datetime.now(timezone.utc)
    return jwt.encode({"sub": subject, "iss": ISSUER, "aud": AUDIENCE,
                       "iat": now, "exp": now + timedelta(minutes=minutes)}, key, algorithm="HS256")
