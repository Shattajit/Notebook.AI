"""Authentication dependencies. CSRF is verified here for every unsafe method."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Request

from app.modules.identity.models import User
from app.modules.identity.security import csrf_token_for, tokens_match
from app.modules.identity.service import resolve_session
from app.shared.infrastructure.deps import SessionDep, SettingsDep
from app.shared.kernel.errors import ForbiddenError, RateLimitedError, UnauthorizedError

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


async def current_user(request: Request, session: SessionDep, settings: SettingsDep) -> User:
    token = request.cookies.get(settings.session_cookie_name)
    if not token:
        raise UnauthorizedError("Authentication required")
    user = await resolve_session(session, token)
    if user is None:
        raise UnauthorizedError("Session expired or invalid", code="session_invalid")
    if request.method not in SAFE_METHODS:
        header = request.headers.get(settings.csrf_header_name, "")
        secret = request.app.state.secrets.session_secret.get_secret_value()
        if not header or not tokens_match(header, csrf_token_for(secret, token)):
            raise ForbiddenError("CSRF validation failed", code="csrf_failed")
    return user


CurrentUser = Annotated[User, Depends(current_user)]


def client_ip(request: Request, trust_forwarded_for: bool) -> str:
    if trust_forwarded_for:
        forwarded = request.headers.get("x-forwarded-for", "")
        first = forwarded.split(",")[-1].strip()  # appended by our proxy, not client-controlled
        if first:
            return first
    return request.client.host if request.client else "unknown"


def auth_rate_limit(request: Request) -> None:
    host = client_ip(request, request.app.state.settings.trust_forwarded_for)
    wait = request.app.state.auth_rate_limiter.check(f"{request.url.path}:{host}")
    if wait is not None:
        raise RateLimitedError(
            "Too many attempts. Please try again shortly.",
            headers={"Retry-After": str(int(wait) + 1)},
        )
