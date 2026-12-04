"""Verify short-lived, signed local assistant identities."""

import os
import re
from datetime import datetime, timedelta, timezone

import jwt

ISSUER = "kisanvaani"
AUDIENCE = "kisanvaani-assistant"


def signing_key() -> str:
    key = os.getenv("JWT_SECRET_KEY", "")
    if len(key.encode()) < 32:
        raise RuntimeError("Set JWT_SECRET_KEY to at least 32 bytes")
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
