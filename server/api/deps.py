"""Shared FastAPI dependencies: DB session and authenticated actor."""
from __future__ import annotations

from dataclasses import dataclass

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from server.core.auth import resolve_token
from server.core.db import get_session
from server.core.security import Actor, Role


@dataclass
class CurrentUser:
    actor: Actor
    user_id: int
    group_id: int


def get_actor(
    authorization: str | None = Header(default=None),
    session: Session = Depends(get_session),
) -> CurrentUser:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "missing bearer token")
    token = authorization.split(" ", 1)[1].strip()
    user = resolve_token(session, token)
    if not user:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid or expired token")
    actor = Actor(id=user.id, role=Role(user.role), member_id=user.member_id)
    return CurrentUser(actor=actor, user_id=user.id, group_id=user.group_id)