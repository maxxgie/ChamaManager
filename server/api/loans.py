"""Loan endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from server.api.deps import get_actor
from server.core.db import get_session
from server.core.security import PermissionError_, RoleGuard
from server.models.loans import Loan
from server.services.ledger import LedgerService
from server.services.loans import LoanError, LoanService

router = APIRouter(prefix="/api/loans", tags=["loans"])


class LoanIn(BaseModel):
    member_id: int
    principal_cents: int
    rate_bp: int
    method: str
    term_months: int
    product: str = "STANDARD"


class LoanOut(BaseModel):
    id: int
    member_id: int
    principal_cents: int
    status: str


class RepayIn(BaseModel):
    amount_cents: int


class ApproveIn(BaseModel):
    applicant_member_id: int | None = None


def _to_out(loan: Loan) -> LoanOut:
    return LoanOut(id=loan.id, member_id=loan.member_id,
                   principal_cents=loan.principal_cents, status=loan.status)


@router.post("", response_model=LoanOut, status_code=status.HTTP_201_CREATED)
def apply_loan(
    body: LoanIn,
    current=Depends(get_actor),
    session: Session = Depends(get_session),
):
    try:
        RoleGuard.require(current.actor, "loans.apply")
    except PermissionError_ as e:
        raise HTTPException(status.HTTP_403_FORBIDDEN, str(e))
    svc = LoanService(session)
    try:
        loan = svc.apply(current.group_id, body.member_id, body.principal_cents,
                         body.rate_bp, body.method, body.term_months, body.product)
    except LoanError as e:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(e))
    session.commit()
    return _to_out(loan)


@router.post("/{loan_id}/approve", response_model=LoanOut)
def approve_loan(
    loan_id: int,
    body: ApproveIn,
    current=Depends(get_actor),
    session: Session = Depends(get_session),
):
    try:
        RoleGuard.require(current.actor, "loans.approve")
    except PermissionError_ as e:
        raise HTTPException(status.HTTP_403_FORBIDDEN, str(e))
    loan = session.get(Loan, loan_id)
    if not loan or loan.group_id != current.group_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "loan not found")
    try:
        svc = LoanService(session)
        svc.approve(loan, approver_user_id=current.user_id,
                    applicant_member_id=body.applicant_member_id)
    except LoanError as e:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(e))
    session.commit()
    return _to_out(loan)


@router.post("/{loan_id}/disburse", response_model=LoanOut)
def disburse_loan(
    loan_id: int,
    current=Depends(get_actor),
    session: Session = Depends(get_session),
):
    try:
        RoleGuard.require(current.actor, "loans.manage")
    except PermissionError_ as e:
        raise HTTPException(status.HTTP_403_FORBIDDEN, str(e))
    loan = session.get(Loan, loan_id)
    if not loan or loan.group_id != current.group_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "loan not found")
    cash = LedgerService(session).fund_balance_cents(current.group_id, "GENERAL")
    try:
        LoanService(session).disburse(loan, created_by=current.user_id,
                                      available_cash_cents=cash)
    except LoanError as e:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(e))
    session.commit()
    return _to_out(loan)


@router.post("/{loan_id}/repay", response_model=LoanOut)
def repay_loan(
    loan_id: int,
    body: RepayIn,
    current=Depends(get_actor),
    session: Session = Depends(get_session),
):
    loan = session.get(Loan, loan_id)
    if not loan or loan.group_id != current.group_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "loan not found")
    cash = LedgerService(session).fund_balance_cents(current.group_id, "GENERAL")
    try:
        LoanService(session).repay(loan, body.amount_cents,
                                   created_by=current.user_id,
                                   available_cash_cents=cash)
    except LoanError as e:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(e))
    session.commit()
    return _to_out(loan)


@router.get("/{loan_id}/schedule")
def loan_schedule(
    loan_id: int,
    current=Depends(get_actor),
    session: Session = Depends(get_session),
):
    loan = session.get(Loan, loan_id)
    if not loan or loan.group_id != current.group_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "loan not found")
    return [
        {
            "due_no": s.due_no,
            "due_date": s.due_date.isoformat(),
            "principal_due_cents": s.principal_due_cents,
            "interest_due_cents": s.interest_due_cents,
            "paid_cents": s.paid_cents,
        }
        for s in sorted(loan.schedules, key=lambda x: x.due_no)
    ]