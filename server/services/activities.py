"""Meetings, fines, welfare, expenses and merry-go-round payouts.

All money actions post through the double-entry ledger, respect available cash,
and never delete financial records (waivers/cancellations carry a reason).
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy.orm import Session

from server.models.activities import (
    Attendance,
    Fine,
    Meeting,
    Rotation,
    WelfareClaim,
)
from server.models.money import Expense
from server.services.accounts import ensure_accounts
from server.services.ledger import LedgerService, Posting


class ActivityError(Exception):
    pass


class MeetingService:
    def __init__(self, session: Session):
        self.session = session

    def create(self, group_id: int, date, agenda: str | None = None) -> Meeting:
        m = Meeting(group_id=group_id, date=date, agenda=agenda)
        self.session.add(m)
        self.session.flush()
        return m

    def mark_attendance(self, meeting_id: int, member_id: int, present: bool) -> Attendance:
        a = Attendance(meeting_id=meeting_id, member_id=member_id, present=present)
        self.session.add(a)
        self.session.flush()
        return a

    def set_minutes(self, meeting_id: int, minutes: str) -> None:
        m = self.session.get(Meeting, meeting_id)
        if not m:
            raise ActivityError("meeting not found")
        m.minutes = minutes
        self.session.flush()


class FineService:
    def __init__(self, session: Session):
        self.session = session
        self.ledger = LedgerService(session)

    def create(self, group_id: int, member_id: int, reason: str,
               amount_cents: int) -> Fine:
        if amount_cents <= 0:
            raise ActivityError("fine must be positive")
        f = Fine(group_id=group_id, member_id=member_id, reason=reason,
                 amount_cents=amount_cents, status="OPEN")
        self.session.add(f)
        self.session.flush()
        return f

    def waive(self, fine_id: int, reason: str) -> None:
        if not reason:
            raise ActivityError("waiver requires a reason")
        f = self.session.get(Fine, fine_id)
        if not f:
            raise ActivityError("fine not found")
        f.status = "WAIVED"
        f.waiver_reason = reason
        self.session.flush()

    def pay(self, fine_id: int, created_by: int, method: str = "CASH") -> str:
        f = self.session.get(Fine, fine_id)
        if not f or f.status != "OPEN":
            raise ActivityError("fine is not open")
        accounts = ensure_accounts(self.session, f.group_id)
        txn_id = uuid.uuid4().hex
        asset = accounts[{"CASH": "CASH", "BANK": "BANK", "MPESA": "MPESA"}.get(method, "CASH")]
        self.ledger.post(
            txn_id,
            [
                Posting(account_id=asset, debit_cents=f.amount_cents),
                Posting(account_id=accounts["FINE"], credit_cents=f.amount_cents),
            ],
            created_by=created_by,
        )
        f.status = "PAID"
        self.session.flush()
        return txn_id


class WelfareService:
    def __init__(self, session: Session):
        self.session = session
        self.ledger = LedgerService(session)

    def claim(self, group_id: int, member_id: int, amount_cents: int) -> WelfareClaim:
        if amount_cents <= 0:
            raise ActivityError("claim must be positive")
        c = WelfareClaim(group_id=group_id, member_id=member_id,
                         amount_cents=amount_cents, status="PENDING")
        self.session.add(c)
        self.session.flush()
        return c

    def pay(self, claim_id: int, created_by: int, available_cash_cents: int) -> str:
        c = self.session.get(WelfareClaim, claim_id)
        if not c or c.status != "PENDING":
            raise ActivityError("claim is not pending")
        if c.amount_cents > available_cash_cents:
            raise ActivityError("insufficient welfare cash")
        accounts = ensure_accounts(self.session, c.group_id)
        txn_id = uuid.uuid4().hex
        self.ledger.post(
            txn_id,
            [
                Posting(account_id=accounts["WELFARE"], debit_cents=c.amount_cents),
                Posting(account_id=accounts["CASH"], credit_cents=c.amount_cents),
            ],
            created_by=created_by,
        )
        c.status = "PAID"
        c.txn_id = txn_id
        self.session.flush()
        return txn_id


class ExpenseService:
    def __init__(self, session: Session):
        self.session = session
        self.ledger = LedgerService(session)

    def record(self, group_id: int, category: str, amount_cents: int,
               created_by: int, receipt_path: str | None = None,
               available_cash_cents: int | None = None) -> Expense:
        if amount_cents <= 0:
            raise ActivityError("expense must be positive")
        if available_cash_cents is not None and amount_cents > available_cash_cents:
            raise ActivityError("insufficient cash for expense")
        accounts = ensure_accounts(self.session, group_id)
        txn_id = uuid.uuid4().hex
        self.ledger.post(
            txn_id,
            [
                Posting(account_id=accounts["EXPENSE"], debit_cents=amount_cents),
                Posting(account_id=accounts["CASH"], credit_cents=amount_cents),
            ],
            created_by=created_by,
        )
        e = Expense(group_id=group_id, category=category, amount_cents=amount_cents,
                    receipt_path=receipt_path, txn_id=txn_id)
        self.session.add(e)
        self.session.flush()
        return e


class PayoutService:
    """Merry-go-round rotation payouts."""

    def __init__(self, session: Session):
        self.session = session
        self.ledger = LedgerService(session)

    def schedule(self, group_id: int, member_id: int, round_no: int,
                 amount_cents: int) -> Rotation:
        r = Rotation(group_id=group_id, member_id=member_id, round_no=round_no,
                     amount_cents=amount_cents, paid=False)
        self.session.add(r)
        self.session.flush()
        return r

    def pay(self, rotation_id: int, created_by: int,
            available_cash_cents: int) -> str:
        r = self.session.get(Rotation, rotation_id)
        if not r or r.paid:
            raise ActivityError("rotation not payable")
        if r.amount_cents > available_cash_cents:
            raise ActivityError("insufficient cash for payout")
        accounts = ensure_accounts(self.session, r.group_id)
        txn_id = uuid.uuid4().hex
        # Payout reduces cash (credit) and records a distribution (debit equity).
        self.ledger.post(
            txn_id,
            [
                Posting(account_id=accounts["DIVIDEND"], debit_cents=r.amount_cents),
                Posting(account_id=accounts["CASH"], credit_cents=r.amount_cents),
            ],
            created_by=created_by,
        )
        r.paid = True
        self.session.flush()
        return txn_id