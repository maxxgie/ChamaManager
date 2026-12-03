"""Authentication endpoints: login, logout, change password."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from server.core.auth import issue_token, revoke_token
from server.core.config import settings
from server.core.db import get_session
from server.core.security import hash_password, verify_password
from server.api.deps import get_actor
from server.models.identity import User

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class LoginIn(BaseModel):
    username: str
    password: str


class TokenOut(BaseModel):
    token: str
    role: str


class ChangePasswordIn(BaseModel):
    old_password: str
    new_password: str


@router.post("/login", response_model=TokenOut)
def login(body: LoginIn, session: Session = Depends(get_session)):
    user = session.scalar(select(User).where(User.username == body.username))
    if not user or not verify_password(user.password_hash, body.password):
        if user:
            user.failed_attempts += 1
            if user.failed_attempts >= settings.max_failed_logins:
                user.locked_until = _utcnow() + timedelta(
                    minutes=settings.lockout_minutes
                )
            session.commit()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid credentials")
    if user.locked_until and user.locked_until > _utcnow():
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "account locked")
    user.failed_attempts = 0
    user.locked_until = None
    token = issue_token(session, user)
    session.commit()
    return TokenOut(token=token, role=user.role)


@router.post("/logout")
def logout(current=Depends(get_actor), session: Session = Depends(get_session)):
    # revoke by resolving the presented token is handled client-side; no-op ack.
    return {"ok": True}


@router.post("/change-password")
def change_password(
    body: ChangePasswordIn,
    current=Depends(get_actor),
    session: Session = Depends(get_session),
):
    user = session.get(User, current.user_id)
    if not verify_password(user.password_hash, body.old_password):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "wrong old password")
    user.password_hash = hash_password(body.new_password)
    session.commit()
    return {"ok": True}