"""Double-entry ledger, accounts and money movement records."""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from server.core.db import Base


class Account(Base):
    __tablename__ = "accounts"
    __table_args__ = (
        UniqueConstraint("group_id", "code", name="uq_account_code"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    group_id: Mapped[int] = mapped_column(ForeignKey("groups.id"))
    code: Mapped[str] = mapped_column(String(20), nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    # ASSET | LIABILITY | EQUITY | INCOME | EXPENSE
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    fund: Mapped[str] = mapped_column(String(50), default="GENERAL")


class LedgerEntry(Base):
    """One side of a double-entry posting. Rows sharing txn_id must balance."""

    __tablename__ = "ledger_entries"
    __table_args__ = (
        CheckConstraint("debit_cents >= 0", name="ck_debit_nonneg"),
        CheckConstraint("credit_cents >= 0", name="ck_credit_nonneg"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    txn_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"))
    debit_cents: Mapped[int] = mapped_column(Integer, default=0)
    credit_cents: Mapped[int] = mapped_column(Integer, default=0)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class Contribution(Base):
    __tablename__ = "contributions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    member_id: Mapped[int] = mapped_column(ForeignKey("members.id"))
    amount_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    period: Mapped[str] = mapped_column(String(20), nullable=False)
    method: Mapped[str] = mapped_column(String(10), nullable=False)  # CASH|BANK|MPESA
    reference: Mapped[Optional[str]] = mapped_column(String(100))
    receipt_no: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    posted_txn_id: Mapped[str] = mapped_column(String(64), nullable=False)


class Receipt(Base):
    __tablename__ = "receipts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    number: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    member_id: Mapped[int] = mapped_column(ForeignKey("members.id"))
    amount_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    method: Mapped[str] = mapped_column(String(10), nullable=False)
    reference: Mapped[Optional[str]] = mapped_column(String(100))


class Expense(Base):
    __tablename__ = "expenses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    group_id: Mapped[int] = mapped_column(ForeignKey("groups.id"))
    category: Mapped[str] = mapped_column(String(50), nullable=False)
    amount_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    receipt_path: Mapped[Optional[str]] = mapped_column(String(500))
    txn_id: Mapped[str] = mapped_column(String(64), nullable=False)