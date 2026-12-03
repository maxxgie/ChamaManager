"""Default chart of accounts and lookup helpers.

Accounts are created per group on demand so services can resolve the correct
ledger account for each side of a posting.
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from server.models.money import Account

# code -> (name, kind, fund)
DEFAULT_ACCOUNTS: dict[str, tuple[str, str, str]] = {
    "CASH": ("Cash on hand", "ASSET", "GENERAL"),
    "BANK": ("Bank account", "ASSET", "GENERAL"),
    "MPESA": ("M-Pesa float", "ASSET", "GENERAL"),
    "SAVINGS": ("Member savings", "EQUITY", "GENERAL"),
    "LOANS": ("Loans receivable", "ASSET", "GENERAL"),
    "INTEREST": ("Interest income", "INCOME", "GENERAL"),
    "PENALTY": ("Penalty income", "INCOME", "GENERAL"),
    "WELFARE": ("Welfare fund", "EQUITY", "WELFARE"),
    "EXPENSE": ("Expenses", "EXPENSE", "GENERAL"),
    "DIVIDEND": ("Dividends paid", "EQUITY", "GENERAL"),
    "FINE": ("Fine income", "INCOME", "GENERAL"),
}


def ensure_accounts(session: Session, group_id: int) -> dict[str, int]:
    """Create any missing default accounts for a group; return code -> id."""
    existing = {
        a.code: a.id
        for a in session.scalars(
            select(Account).where(Account.group_id == group_id)
        )
    }
    for code, (name, kind, fund) in DEFAULT_ACCOUNTS.items():
        if code not in existing:
            acct = Account(group_id=group_id, code=code, name=name, kind=kind, fund=fund)
            session.add(acct)
            session.flush()
            existing[code] = acct.id
    return existing


def method_asset_code(method: str) -> str:
    return {"CASH": "CASH", "BANK": "BANK", "MPESA": "MPESA"}.get(method, "CASH")