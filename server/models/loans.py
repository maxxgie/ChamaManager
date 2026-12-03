"""Loan, guarantor, schedule, repayment and penalty models."""
from __future__ import annotations

from datetime import date
from typing import Optional

from sqlalchemy import Date, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from server.core.db import Base


class Loan(Base):
    __tablename__ = "loans"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    group_id: Mapped[int] = mapped_column(ForeignKey("groups.id"))
    member_id: Mapped[int] = mapped_column(ForeignKey("members.id"))
    product: Mapped[str] = mapped_column(String(50), default="STANDARD")
    principal_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    rate_bp: Mapped[int] = mapped_column(Integer, nullable=False)  # monthly basis points
    method: Mapped[str] = mapped_column(String(10), nullable=False)  # FLAT|REDUCING
    term_months: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="PENDING")
    approved_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"))
    disbursed_txn_id: Mapped[Optional[str]] = mapped_column(String(64))

    guarantors: Mapped[list["Guarantor"]] = relationship(
        back_populates="loan", cascade="all, delete-orphan"
    )
    schedules: Mapped[list["Schedule"]] = relationship(
        back_populates="loan", cascade="all, delete-orphan"
    )


class Guarantor(Base):
    __tablename__ = "guarantors"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    loan_id: Mapped[int] = mapped_column(ForeignKey("loans.id"))
    member_id: Mapped[int] = mapped_column(ForeignKey("members.id"))
    guaranteed_cents: Mapped[int] = mapped_column(Integer, default=0)
    consent: Mapped[str] = mapped_column(String(10), default="PENDING")  # PENDING|GRANTED

    loan: Mapped["Loan"] = relationship(back_populates="guarantors")


class Schedule(Base):
    __tablename__ = "schedules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    loan_id: Mapped[int] = mapped_column(ForeignKey("loans.id"))
    due_no: Mapped[int] = mapped_column(Integer, nullable=False)
    due_date: Mapped[date] = mapped_column(Date, nullable=False)
    principal_due_cents: Mapped[int] = mapped_column(Integer, default=0)
    interest_due_cents: Mapped[int] = mapped_column(Integer, default=0)
    paid_cents: Mapped[int] = mapped_column(Integer, default=0)

    loan: Mapped["Loan"] = relationship(back_populates="schedules")


class Repayment(Base):
    __tablename__ = "repayments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    loan_id: Mapped[int] = mapped_column(ForeignKey("loans.id"))
    amount_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    # JSON string: {"penalty":x,"interest":y,"principal":z}
    allocation_json: Mapped[str] = mapped_column(String(200), nullable=False)
    txn_id: Mapped[str] = mapped_column(String(64), nullable=False)


class Penalty(Base):
    __tablename__ = "penalties"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    loan_id: Mapped[int] = mapped_column(ForeignKey("loans.id"))
    kind: Mapped[str] = mapped_column(String(50), nullable=False)
    amount_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="OPEN")  # OPEN|PAID|WAIVED