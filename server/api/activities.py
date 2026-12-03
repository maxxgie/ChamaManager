"""Activities endpoints: fines, meetings, welfare, expenses, payouts."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from server.api.deps import get_actor
from server.core.db import get_session
from server.services.activities import (
    ActivityError,
    ExpenseService,
    FineService,
    MeetingService,
    PayoutService,
    WelfareService,
)
from server.services.ledger import LedgerService

router = APIRouter(prefix="/api", tags=["activities"])


def _cash(session: Session, group_id: int) -> int:
    return LedgerService(session).fund_balance_cents(group_id, "GENERAL")


# ---- fines ----
class FineIn(BaseModel):
    member_id: int
    reason: str
    amount_cents: int


class WaiveIn(BaseModel):
    reason: str


@router.post("/fines", status_code=status.HTTP_201_CREATED)
def create_fine(body: FineIn, current=Depends(get_actor),
                session: Session = Depends(get_session)):
    f = FineService(session).create(current.group_id, body.member_id, body.reason,
                                    body.amount_cents)
    session.commit()
    return {"id": f.id, "status": f.status}


@router.post("/fines/{fine_id}/waive")
def waive_fine(fine_id: int, body: WaiveIn, current=Depends(get_actor),
               session: Session = Depends(get_session)):
    try:
        FineService(session).waive(fine_id, body.reason)
    except ActivityError as e:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(e))
    session.commit()
    return {"ok": True}


@router.post("/fines/{fine_id}/pay")
def pay_fine(fine_id: int, current=Depends(get_actor),
             session: Session = Depends(get_session)):
    try:
        txn = FineService(session).pay(fine_id, created_by=current.user_id)
    except ActivityError as e:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(e))
    session.commit()
    return {"txn_id": txn}


# ---- meetings ----
class MeetingIn(BaseModel):
    date: str
    agenda: str | None = None


class AttendanceIn(BaseModel):
    member_id: int
    present: bool


@router.post("/meetings", status_code=status.HTTP_201_CREATED)
def create_meeting(body: MeetingIn, current=Depends(get_actor),
                   session: Session = Depends(get_session)):
    from datetime import date as date_cls

    mt = MeetingService(session).create(current.group_id,
                                        date_cls.fromisoformat(body.date), body.agenda)
    session.commit()
    return {"id": mt.id}


@router.post("/meetings/{meeting_id}/attendance")
def mark_attendance(meeting_id: int, body: AttendanceIn,
                    current=Depends(get_actor), session: Session = Depends(get_session)):
    MeetingService(session).mark_attendance(meeting_id, body.member_id, body.present)
    session.commit()
    return {"ok": True}


# ---- welfare ----
class ClaimIn(BaseModel):
    member_id: int
    amount_cents: int


@router.post("/welfare/claims", status_code=status.HTTP_201_CREATED)
def welfare_claim(body: ClaimIn, current=Depends(get_actor),
                  session: Session = Depends(get_session)):
    c = WelfareService(session).claim(current.group_id, body.member_id,
                                      body.amount_cents)
    session.commit()
    return {"id": c.id, "status": c.status}


@router.post("/welfare/claims/{claim_id}/pay")
def welfare_pay(claim_id: int, current=Depends(get_actor),
                session: Session = Depends(get_session)):
    try:
        txn = WelfareService(session).pay(claim_id, created_by=current.user_id,
                                          available_cash_cents=_cash(session, current.group_id))
    except ActivityError as e:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(e))
    session.commit()
    return {"txn_id": txn}


# ---- expenses ----
class ExpenseIn(BaseModel):
    category: str
    amount_cents: int
    receipt_path: str | None = None


@router.post("/expenses", status_code=status.HTTP_201_CREATED)
def create_expense(body: ExpenseIn, current=Depends(get_actor),
                   session: Session = Depends(get_session)):
    try:
        e = ExpenseService(session).record(
            current.group_id, body.category, body.amount_cents,
            created_by=current.user_id, receipt_path=body.receipt_path,
            available_cash_cents=_cash(session, current.group_id),
        )
    except ActivityError as e:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(e))
    session.commit()
    return {"id": e.id, "txn_id": e.txn_id}


# ---- merry-go-round payouts ----
class RotationIn(BaseModel):
    member_id: int
    round_no: int
    amount_cents: int


@router.post("/rotations", status_code=status.HTTP_201_CREATED)
def create_rotation(body: RotationIn, current=Depends(get_actor),
                    session: Session = Depends(get_session)):
    r = PayoutService(session).schedule(current.group_id, body.member_id,
                                        body.round_no, body.amount_cents)
    session.commit()
    return {"id": r.id}


@router.post("/rotations/{rotation_id}/pay")
def pay_rotation(rotation_id: int, current=Depends(get_actor),
                 session: Session = Depends(get_session)):
    try:
        txn = PayoutService(session).pay(
            rotation_id, created_by=current.user_id,
            available_cash_cents=_cash(session, current.group_id),
        )
    except ActivityError as e:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(e))
    session.commit()
    return {"txn_id": txn}