"""Member and related party models."""
from __future__ import annotations

from datetime import date
from typing import Optional

from sqlalchemy import Date, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from server.core.db import Base


class Member(Base):
    __tablename__ = "members"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    group_id: Mapped[int] = mapped_column(ForeignKey("groups.id"))
    national_id: Mapped[str] = mapped_column(String(50), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    phone: Mapped[str] = mapped_column(String(30), nullable=False)
    join_date: Mapped[date] = mapped_column(Date, default=date.today)
    status: Mapped[str] = mapped_column(String(20), default="ACTIVE")
    photo: Mapped[Optional[str]] = mapped_column(Text)

    group = relationship("Group", back_populates="members")
    next_of_kin: Mapped[Optional["NextOfKin"]] = relationship(
        back_populates="member", uselist=False, cascade="all, delete-orphan"
    )
    beneficiaries: Mapped[list["Beneficiary"]] = relationship(
        back_populates="member", cascade="all, delete-orphan"
    )


class NextOfKin(Base):
    __tablename__ = "next_of_kin"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    member_id: Mapped[int] = mapped_column(ForeignKey("members.id"), unique=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    phone: Mapped[str] = mapped_column(String(30), nullable=False)
    relationship_type: Mapped[Optional[str]] = mapped_column(String(50))

    member: Mapped["Member"] = relationship(back_populates="next_of_kin")


class Beneficiary(Base):
    __tablename__ = "beneficiaries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    member_id: Mapped[int] = mapped_column(ForeignKey("members.id"))
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    phone: Mapped[str] = mapped_column(String(30), nullable=False)
    share_bp: Mapped[int] = mapped_column(Integer, default=10000)  # basis points

    member: Mapped["Member"] = relationship(back_populates="beneficiaries")


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    member_id: Mapped[int] = mapped_column(ForeignKey("members.id"))
    kind: Mapped[str] = mapped_column(String(50), nullable=False)
    path: Mapped[str] = mapped_column(Text, nullable=False)