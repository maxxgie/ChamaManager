"""Double-entry ledger posting and balance queries.

The ledger is the source of truth for money. Every posting must balance:
sum(debit_cents) == sum(credit_cents) for a given txn_id.
"""
from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from server.models.money import Account, LedgerEntry


class LedgerError(Exception):
    pass


@dataclass(frozen=True)
class Posting:
    account_id: int
    debit_cents: int = 0
    credit_cents: int = 0


class LedgerService:
    def __init__(self, session: Session):
        self.session = session

    def post(self, txn_id: str, postings: list[Posting], created_by: int) -> None:
        """Write a balanced set of ledger rows for txn_id.

        Caller is responsible for the surrounding transaction boundary; this
        method adds rows to the current session without committing.
        """
        if not txn_id:
            raise LedgerError("txn_id required")
        if len(postings) < 2:
            raise LedgerError("a transaction needs at least two postings")
        total_debit = sum(p.debit_cents for p in postings)
        total_credit = sum(p.credit_cents for p in postings)
        if total_debit != total_credit:
            raise LedgerError(
                f"unbalanced posting: debit={total_debit} credit={total_credit}"
            )
        if total_debit == 0:
            raise LedgerError("posting must move a non-zero amount")
        for p in postings:
            if p.debit_cents < 0 or p.credit_cents < 0:
                raise LedgerError("negative amounts are not allowed")
            if p.debit_cents and p.credit_cents:
                raise LedgerError("a posting cannot be both debit and credit")
            self.session.add(
                LedgerEntry(
                    txn_id=txn_id,
                    account_id=p.account_id,
                    debit_cents=p.debit_cents,
                    credit_cents=p.credit_cents,
                    created_by=created_by,
                )
            )

    def account_balance_cents(self, account_id: int) -> int:
        """Signed balance: debits minus credits (asset/expense positive)."""
        debit = self.session.scalar(
            select(func.coalesce(func.sum(LedgerEntry.debit_cents), 0)).where(
                LedgerEntry.account_id == account_id
            )
        )
        credit = self.session.scalar(
            select(func.coalesce(func.sum(LedgerEntry.credit_cents), 0)).where(
                LedgerEntry.account_id == account_id
            )
        )
        return int(debit) - int(credit)

    def fund_balance_cents(self, group_id: int, fund: str) -> int:
        """Available cash for a fund = asset debits - asset credits in that fund."""
        row = self.session.execute(
            select(
                func.coalesce(func.sum(LedgerEntry.debit_cents), 0),
                func.coalesce(func.sum(LedgerEntry.credit_cents), 0),
            )
            .join(Account, Account.id == LedgerEntry.account_id)
            .where(Account.group_id == group_id, Account.kind == "ASSET",
                   Account.fund == fund)
        )
        debit, credit = row.one()
        return int(debit) - int(credit)

    def txn_balances(self, txn_id: str) -> tuple[int, int]:
        row = self.session.execute(
            select(
                func.coalesce(func.sum(LedgerEntry.debit_cents), 0),
                func.coalesce(func.sum(LedgerEntry.credit_cents), 0),
            ).where(LedgerEntry.txn_id == txn_id)
        )
        return row.one()