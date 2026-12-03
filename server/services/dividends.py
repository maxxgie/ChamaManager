"""Dividend preview and posting.

Dividend share = distributable profit x member savings / total savings.
Preview before posting; nobody approves their own payout; payout <= cash.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from server.models.activities import Dividend
from server.models.members import Member
from server.models.money import Contribution
from server.services.accounts import ensure_accounts
from server.services.ledger import LedgerService, Posting
from server.services.money import dividend_share_cents


class DividendError(Exception):
    pass


@dataclass(frozen=True)
class DividendLine:
    member_id: int
    savings_cents: int
    share_cents: int


@dataclass(frozen=True)
class DividendPreview:
    year: int
    total_profit_cents: int
    total_savings_cents: int
    lines: list[DividendLine]


class DividendService:
    def __init__(self, session: Session):
        self.session = session
        self.ledger = LedgerService(session)

    def savings_by_member(self, group_id: int) -> dict[int, int]:
        rows = self.session.execute(
            select(Contribution.member_id, func.sum(Contribution.amount_cents))
            .join(Member, Member.id == Contribution.member_id)
            .where(Member.group_id == group_id)
            .group_by(Contribution.member_id)
        )
        return {mid: int(total or 0) for mid, total in rows}

    def preview(self, group_id: int, year: int, profit_cents: int) -> DividendPreview:
        if profit_cents < 0:
            raise DividendError("profit must be non-negative")
        savings = self.savings_by_member(group_id)
        total_savings = sum(savings.values())
        lines = [
            DividendLine(mid, sav, dividend_share_cents(profit_cents, sav, total_savings))
            for mid, sav in sorted(savings.items())
        ]
        return DividendPreview(year, profit_cents, total_savings, lines)

    def post(self, group_id: int, preview: DividendPreview, created_by: int,
             applicant_member_id: int | None, available_cash_cents: int) -> str:
        if applicant_member_id is not None and created_by == applicant_member_id:
            raise DividendError("you cannot approve your own payout")
        total = sum(line.share_cents for line in preview.lines)
        if total > available_cash_cents:
            raise DividendError("insufficient cash for dividends")

        accounts = ensure_accounts(self.session, group_id)
        txn_id = uuid.uuid4().hex
        postings: list[Posting] = [
            Posting(account_id=accounts["DIVIDEND"], debit_cents=total),
            Posting(account_id=accounts["CASH"], credit_cents=total),
        ]
        self.ledger.post(txn_id, postings, created_by=created_by)
        self.session.add(
            Dividend(
                group_id=group_id,
                year=preview.year,
                total_cents=total,
                formula="SAVINGS_SHARE",
                posted_txn_id=txn_id,
            )
        )
        self.session.flush()
        return txn_id