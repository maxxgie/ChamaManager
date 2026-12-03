"""Contribution endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from server.api.deps import get_actor
from server.core.db import get_session
from server.core.security import PermissionError_, RoleGuard
from server.services.contributions import ContributionError, ContributionService

router = APIRouter(prefix="/api/contributions", tags=["contributions"])


class ContributionIn(BaseModel):
    member_id: int
    amount_cents: int
    period: str
    method: str
    reference: str | None = None


class ContributionOut(BaseModel):
    contribution_id: int
    receipt_no: str
    txn_id: str
    amount_cents: int


@router.post("", response_model=ContributionOut, status_code=status.HTTP_201_CREATED)
def create_contribution(
    body: ContributionIn,
    current=Depends(get_actor),
    session: Session = Depends(get_session),
):
    try:
        RoleGuard.require(current.actor, "contributions.record")
    except PermissionError_ as e:
        raise HTTPException(status.HTTP_403_FORBIDDEN, str(e))
    svc = ContributionService(session)
    try:
        result = svc.record(
            current.group_id, body.member_id, body.amount_cents, body.period,
            body.method, created_by=current.user_id, reference=body.reference,
        )
    except ContributionError as e:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(e))
    session.commit()
    return ContributionOut(
        contribution_id=result.contribution_id, receipt_no=result.receipt_no,
        txn_id=result.txn_id, amount_cents=result.amount_cents,
    )