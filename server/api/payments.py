"""Payments and M-Pesa endpoints: STK Push, callback, B2C, reconciliation."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from server.api.deps import get_actor
from server.core.db import get_session
from server.integrations.mpesa import get_mpesa_provider
from server.services.payments import PaymentError, PaymentService

router = APIRouter(prefix="/api", tags=["payments"])


class StkIn(BaseModel):
    member_id: int
    phone: str
    amount_cents: int
    period: str


class CallbackIn(BaseModel):
    receipt_no: str
    phone: str
    amount_cents: int
    member_id: int
    period: str


class B2cIn(BaseModel):
    phone: str
    amount_cents: int
    remarks: str
    applicant_user_id: int


def _svc(session: Session) -> PaymentService:
    return PaymentService(session, get_mpesa_provider())


@router.post("/payments/stk", status_code=status.HTTP_201_CREATED)
def stk_push(body: StkIn, current=Depends(get_actor),
             session: Session = Depends(get_session)):
    try:
        txn = _svc(session).stk_push(current.group_id, body.member_id, body.phone,
                                     body.amount_cents, body.period)
    except PaymentError as e:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(e))
    session.commit()
    return {"checkout_id": txn.checkout_id, "receipt_no": txn.receipt_no,
            "status": txn.status}


@router.post("/mpesa/callback")
def mpesa_callback(body: CallbackIn, current=Depends(get_actor),
                   session: Session = Depends(get_session)):
    """Idempotent: each receipt posts exactly once."""
    try:
        outcome = _svc(session).handle_callback(
            body.receipt_no, body.phone, body.amount_cents, current.group_id,
            body.member_id, body.period, created_by=current.user_id,
        )
    except PaymentError as e:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(e))
    session.commit()
    return {"posted": outcome.posted, "already_posted": outcome.already_posted,
            "receipt_no": outcome.receipt_no}


@router.post("/payments/b2c", status_code=status.HTTP_201_CREATED)
def b2c_disburse(body: B2cIn, current=Depends(get_actor),
                 session: Session = Depends(get_session)):
    try:
        txn = _svc(session).b2c_disburse(
            current.group_id, body.phone, body.amount_cents, body.remarks,
            approver_user_id=current.user_id, applicant_user_id=body.applicant_user_id,
        )
    except PaymentError as e:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(e))
    session.commit()
    return {"receipt_no": txn.receipt_no, "status": txn.status}


@router.post("/mpesa/reconcile")
def mpesa_reconcile(current=Depends(get_actor),
                    session: Session = Depends(get_session)):
    return _svc(session).reconcile(current.group_id)