"""M-Pesa payment processing.

- STK Push: start a prompt, record a pending transaction.
- Callback: idempotent by receipt_no; posts the contribution exactly once.
- C2B: confirm a Paybill/Till payment and post once.
- B2C: disburse (requires second-person approval).
- Status: verify pending/timed-out transactions before any retry.
- Reconciliation: compare M-Pesa rows with system postings.
"""
from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from server.integrations.mpesa import MpesaProvider, MpesaResult
from server.models.integration import MpesaTransaction
from server.services.contributions import ContributionService


class PaymentError(Exception):
    pass


@dataclass(frozen=True)
class CallbackOutcome:
    posted: bool
    already_posted: bool
    receipt_no: str
    contribution_id: int | None = None


class PaymentService:
    def __init__(self, session: Session, provider: MpesaProvider):
        self.session = session
        self.provider = provider

    def stk_push(self, group_id: int, member_id: int, phone: str,
                 amount_cents: int, period: str) -> MpesaTransaction:
        if amount_cents <= 0:
            raise PaymentError("amount must be positive")
        result = self.provider.stk_push(phone, amount_cents, account_ref=period)
        txn = MpesaTransaction(
            receipt_no=result.receipt_no,
            checkout_id=result.checkout_id,
            phone=phone,
            amount_cents=amount_cents,
            type="STK",
            status=result.status,
            posted=False,
        )
        self.session.add(txn)
        self.session.flush()
        return txn

    def handle_callback(self, receipt_no: str, phone: str, amount_cents: int,
                        group_id: int, member_id: int, period: str,
                        created_by: int) -> CallbackOutcome:
        """Idempotently post a confirmed payment. Each receipt posts once."""
        existing = self.session.scalar(
            select(MpesaTransaction).where(MpesaTransaction.receipt_no == receipt_no)
        )
        if existing and existing.posted:
            return CallbackOutcome(True, True, receipt_no, None)

        result = self.provider.c2b_confirm(receipt_no, phone, amount_cents)
        contribution = ContributionService(self.session).record(
            group_id, member_id, amount_cents, period, "MPESA",
            created_by=created_by, reference=receipt_no,
        )
        if existing:
            existing.status = "SUCCESS"
            existing.posted = True
        else:
            self.session.add(
                MpesaTransaction(
                    receipt_no=receipt_no,
                    checkout_id=result.checkout_id,
                    phone=phone,
                    amount_cents=amount_cents,
                    type="C2B",
                    status="SUCCESS",
                    posted=True,
                )
            )
        self.session.flush()
        return CallbackOutcome(True, False, receipt_no, contribution.contribution_id)

    def b2c_disburse(self, group_id: int, phone: str, amount_cents: int,
                     remarks: str, approver_user_id: int,
                     applicant_user_id: int) -> MpesaTransaction:
        """Two-person approval is required for disbursement."""
        if approver_user_id == applicant_user_id:
            raise PaymentError("disbursement requires a second approver")
        result = self.provider.b2c_disburse(phone, amount_cents, remarks)
        txn = MpesaTransaction(
            receipt_no=result.receipt_no,
            checkout_id=result.checkout_id,
            phone=phone,
            amount_cents=amount_cents,
            type="B2C",
            status=result.status,
            posted=True,
        )
        self.session.add(txn)
        self.session.flush()
        return txn

    def verify_status(self, checkout_id: str) -> MpesaResult:
        """Verify a pending/timed-out transaction before any retry."""
        txn = self.session.scalar(
            select(MpesaTransaction).where(MpesaTransaction.checkout_id == checkout_id)
        )
        if not txn:
            raise PaymentError("unknown checkout id")
        result = self.provider.query_status(checkout_id)
        txn.status = result.status
        self.session.flush()
        return result

    def reconcile(self, group_id: int) -> dict[str, list[str]]:
        """Daily comparison: M-Pesa rows that never posted are flagged."""
        pending = self.session.scalars(
            select(MpesaTransaction).where(
                MpesaTransaction.type.in_(("STK", "C2B")),
                MpesaTransaction.posted.is_(False),
            )
        )
        unmatched = [t.receipt_no for t in pending]
        return {"unmatched_receipts": unmatched}