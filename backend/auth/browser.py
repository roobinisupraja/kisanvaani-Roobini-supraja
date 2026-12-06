"""Cookie transport for the existing cooperative bearer JWT."""

import jwt
from fastapi import Depends, HTTPException, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from backend.auth.tokens import verify

SESSION_COOKIE = "__Host-kisanvaani_session"
COOKIE_OPTIONS = {"path": "/", "secure": True, "httponly": True, "samesite": "lax"}
BEARER = HTTPBearer(auto_error=False)


def require_browser_write(request: Request) -> None:
    # Cross-origin forms cannot set this header. Cross-origin scripts need a CORS
    # preflight, which this gateway does not grant for authenticated writes.
    if request.headers.get("x-kisanvaani-session") != "1" or request.headers.get(
        "sec-fetch-site"
    ) not in (None, "same-origin"):
        raise HTTPException(403, "Same-origin session request required")


def bearer_required() -> HTTPException:
    return HTTPException(401, "Valid bearer token required", headers={"WWW-Authenticate": "Bearer"})


def subject(request: Request, credential: HTTPAuthorizationCredentials | None = Depends(BEARER)) -> str:
    if credential is not None:
        try:
            return verify(credential.credentials, request.app.state.key)
        except jwt.InvalidTokenError:
            raise bearer_required() from None
    if "authorization" in request.headers:
        raise bearer_required()
    token = request.cookies.get(SESSION_COOKIE)
    if token is None:
        raise bearer_required()
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        require_browser_write(request)
    try:
        return verify(token, request.app.state.key)
    except jwt.InvalidTokenError as exc:
        response = Response()
        response.delete_cookie(SESSION_COOKIE, **COOKIE_OPTIONS)
        expired = isinstance(exc, jwt.ExpiredSignatureError)
        raise HTTPException(
            401,
            {"code": "session_expired" if expired else "session_invalid",
             "message": "Your session expired. Sign in again." if expired else "Your session is invalid. Sign in again."},
            headers={"Set-Cookie": response.headers["set-cookie"], "Cache-Control": "no-store"},
        ) from None

