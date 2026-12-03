"""Contribution recording with receipts and double-entry posting."""
from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from server.models.members import Member
from server.models.money import Contribution, Receipt
from server.services.accounts import ensure_accounts, method_asset_code
from server.services.ledger import LedgerService, Posting


class ContributionError(Exception):
    pass


@dataclass(frozen=True)
class ContributionResult:
    contribution_id: int
    receipt_no: str
    txn_id: str
    amount_cents: int


class ContributionService:
    def __init__(self, session: Session):
        self.session = session
        self.ledger = LedgerService(session)

    def record(
        self,
        group_id: int,
        member_id: int,
        amount_cents: int,
        period: str,
        method: str,
        created_by: int,
        reference: str | None = None,
    ) -> ContributionResult:
        if amount_cents <= 0:
            raise ContributionError("amount must be positive")
        if method not in ("CASH", "BANK", "MPESA"):
            raise ContributionError("invalid method")
        if reference and self._reference_exists(group_id, reference):
            raise ContributionError("duplicate reference")

        accounts = ensure_accounts(self.session, group_id)
        txn_id = uuid.uuid4().hex
        receipt_no = self._next_receipt_no(group_id)

        asset = accounts[method_asset_code(method)]
        savings = accounts["SAVINGS"]

        self.ledger.post(
            txn_id,
            [
                Posting(account_id=asset, debit_cents=amount_cents),
                Posting(account_id=savings, credit_cents=amount_cents),
            ],
            created_by=created_by,
        )

        contribution = Contribution(
            member_id=member_id,
            amount_cents=amount_cents,
            period=period,
            method=method,
            reference=reference,
            receipt_no=receipt_no,
            posted_txn_id=txn_id,
        )
        self.session.add(contribution)
        self.session.add(
            Receipt(
                number=receipt_no,
                member_id=member_id,
                amount_cents=amount_cents,
                method=method,
                reference=reference,
            )
        )
        self.session.flush()
        return ContributionResult(
            contribution_id=contribution.id,
            receipt_no=receipt_no,
            txn_id=txn_id,
            amount_cents=amount_cents,
        )

    def _reference_exists(self, group_id: int, reference: str) -> bool:
        return self.session.scalar(
            select(Contribution.id)
            .join(Member, Member.id == Contribution.member_id)
            .where(Member.group_id == group_id, Contribution.reference == reference)
        ) is not None

    def _next_receipt_no(self, group_id: int) -> str:
        # Receipt numbers are globally unique; prefix with group for readability.
        count = self.session.scalar(select(func.count(Receipt.id))) or 0
        return f"RCP-{group_id}-{count + 1:06d}"