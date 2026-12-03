"""Member endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from server.api.deps import get_actor
from server.core.db import get_session
from server.core.security import PermissionError_, RoleGuard
from server.models.members import Member

router = APIRouter(prefix="/api/members", tags=["members"])


class MemberIn(BaseModel):
    national_id: str
    name: str
    phone: str


class MemberOut(BaseModel):
    id: int
    national_id: str
    name: str
    phone: str
    status: str


def _to_out(m: Member) -> MemberOut:
    return MemberOut(id=m.id, national_id=m.national_id, name=m.name,
                     phone=m.phone, status=m.status)


@router.get("", response_model=list[MemberOut])
def list_members(current=Depends(get_actor), session: Session = Depends(get_session)):
    rows = session.scalars(
        select(Member).where(Member.group_id == current.group_id)
    )
    return [_to_out(m) for m in rows]


@router.post("", response_model=MemberOut, status_code=status.HTTP_201_CREATED)
def create_member(
    body: MemberIn,
    current=Depends(get_actor),
    session: Session = Depends(get_session),
):
    try:
        RoleGuard.require(current.actor, "members.manage")
    except PermissionError_ as e:
        raise HTTPException(status.HTTP_403_FORBIDDEN, str(e))
    dup = session.scalar(
        select(Member).where(Member.group_id == current.group_id,
                             Member.national_id == body.national_id)
    )
    if dup:
        raise HTTPException(status.HTTP_409_CONFLICT, "duplicate national ID")
    m = Member(group_id=current.group_id, national_id=body.national_id,
               name=body.name, phone=body.phone)
    session.add(m)
    session.commit()
    return _to_out(m)


@router.get("/{member_id}", response_model=MemberOut)
def get_member(
    member_id: int,
    current=Depends(get_actor),
    session: Session = Depends(get_session),
):
    m = session.get(Member, member_id)
    if not m or m.group_id != current.group_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "member not found")
    return _to_out(m)