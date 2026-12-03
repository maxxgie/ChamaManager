"""Dividend endpoints: preview and post."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from server.api.deps import get_actor
from server.core.db import get_session
from server.core.security import PermissionError_, RoleGuard
from server.services.dividends import DividendError, DividendService
from server.services.ledger import LedgerService

router = APIRouter(prefix="/api/dividends", tags=["dividends"])


class PreviewIn(BaseModel):
    year: int
    profit_cents: int


class PostIn(BaseModel):
    year: int
    profit_cents: int
    applicant_member_id: int | None = None


@router.post("/preview")
def preview_dividends(
    body: PreviewIn,
    current=Depends(get_actor),
    session: Session = Depends(get_session),
):
    try:
        RoleGuard.require(current.actor, "reports.view")
    except PermissionError_ as e:
        raise HTTPException(status.HTTP_403_FORBIDDEN, str(e))
    try:
        preview = DividendService(session).preview(current.group_id, body.year,
                                                   body.profit_cents)
    except DividendError as e:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(e))
    return {
        "year": preview.year,
        "total_profit_cents": preview.total_profit_cents,
        "total_savings_cents": preview.total_savings_cents,
        "lines": [
            {"member_id": ln.member_id, "savings_cents": ln.savings_cents,
             "share_cents": ln.share_cents}
            for ln in preview.lines
        ],
    }


@router.post("/post", status_code=status.HTTP_201_CREATED)
def post_dividends(
    body: PostIn,
    current=Depends(get_actor),
    session: Session = Depends(get_session),
):
    try:
        RoleGuard.require(current.actor, "dividends.post")
    except PermissionError_ as e:
        raise HTTPException(status.HTTP_403_FORBIDDEN, str(e))
    svc = DividendService(session)
    try:
        preview = svc.preview(current.group_id, body.year, body.profit_cents)
        cash = LedgerService(session).fund_balance_cents(current.group_id, "GENERAL")
        txn = svc.post(current.group_id, preview, created_by=current.user_id,
                       applicant_member_id=body.applicant_member_id,
                       available_cash_cents=cash)
    except DividendError as e:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(e))
    session.commit()
    return {"txn_id": txn, "ok": True}