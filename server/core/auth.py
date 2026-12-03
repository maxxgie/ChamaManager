"""Token issue/verify helpers (opaque session tokens, hashed at rest)."""
from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from server.core.config import settings
from server.models.identity import Session as SessionModel, User


def _utcnow() -> datetime:
    """Naive UTC timestamp (matches naive DateTime columns)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def issue_token(session: Session, user: User, device: str | None = None) -> str:
    token = secrets.token_urlsafe(32)
    ttl = timedelta(minutes=settings.access_token_ttl_minutes)
    session.add(
        SessionModel(
            user_id=user.id,
            token_hash=_hash(token),
            device=device,
            expires_at=_utcnow() + ttl,
        )
    )
    session.flush()
    return token


def resolve_token(session: Session, token: str) -> User | None:
    row = session.scalar(
        select(SessionModel).where(SessionModel.token_hash == _hash(token))
    )
    if not row or row.expires_at < _utcnow():
        return None
    user = session.get(User, row.user_id)
    if not user or not user.is_active:
        return None
    return user


def revoke_token(session: Session, token: str) -> None:
    row = session.scalar(
        select(SessionModel).where(SessionModel.token_hash == _hash(token))
    )
    if row:
        session.delete(row)
        session.flush()