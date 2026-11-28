from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.modules.identity.models import User, UserSession
from app.modules.identity.security import (
    hash_password,
    hash_token,
    new_session_token,
    verify_password,
)
from app.shared.kernel.errors import AppError, ConflictError, UnauthorizedError

LAST_USED_THROTTLE = timedelta(minutes=1)


def normalize_email(email: str) -> str:
    return email.strip().lower()


def validate_password(password: str, settings: Settings) -> None:
    if len(password) < settings.password_min_length:
        raise AppError(
            f"Password must be at least {settings.password_min_length} characters",
            code="weak_password",
            status_code=422,
        )
    if len(password) > settings.password_max_length:
        raise AppError(
            f"Password must be at most {settings.password_max_length} characters",
            code="weak_password",
            status_code=422,
        )


async def register_user(
    session: AsyncSession, settings: Settings, email: str, password: str, display_name: str
) -> User:
    validate_password(password, settings)
    user = User(
        email=normalize_email(email),
        password_hash=hash_password(password),
        display_name=display_name,
    )
    session.add(user)
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise ConflictError("An account with this email already exists") from exc
    return user


async def authenticate(session: AsyncSession, email: str, password: str) -> User:
    user = await session.scalar(select(User).where(User.email == normalize_email(email)))
    ok = verify_password(password, user.password_hash if user else None)
    if not ok or user is None:
        raise UnauthorizedError("Invalid email or password", code="invalid_credentials")
    return user


async def start_session(session: AsyncSession, settings: Settings, user: User) -> str:
    """Create a server-side session; returns the raw token (only its hash is stored)."""
    now = datetime.now(UTC)
    await session.execute(
        delete(UserSession).where(UserSession.user_id == user.id, UserSession.expires_at < now)
    )
    token = new_session_token()
    session.add(
        UserSession(
            user_id=user.id,
            token_hash=hash_token(token),
            expires_at=now + timedelta(hours=settings.session_ttl_hours),
            last_used_at=now,
        )
    )
    await session.commit()
    return token


async def resolve_session(session: AsyncSession, token: str) -> User | None:
    now = datetime.now(UTC)
    row = (
        await session.execute(
            select(UserSession, User)
            .join(User, User.id == UserSession.user_id)
            .where(UserSession.token_hash == hash_token(token), UserSession.expires_at > now)
        )
    ).first()
    if row is None:
        return None
    user_session, user = row
    if now - user_session.last_used_at > LAST_USED_THROTTLE:
        user_session.last_used_at = now
        await session.commit()
    return user


async def revoke_session(session: AsyncSession, token: str) -> None:
    await session.execute(delete(UserSession).where(UserSession.token_hash == hash_token(token)))
    await session.commit()
