"""ORM models for Chama Manager.

Importing this package registers every table on Base.metadata.
"""
from server.models.identity import Group, GroupSettings, User, Session, AuditLog
from server.models.members import Member, NextOfKin, Beneficiary, Document
from server.models.money import (
    Account,
    LedgerEntry,
    Contribution,
    Receipt,
    Expense,
)
from server.models.loans import Loan, Guarantor, Schedule, Repayment, Penalty
from server.models.activities import (
    Meeting,
    Attendance,
    Fine,
    WelfareClaim,
    Rotation,
    Dividend,
)
from server.models.integration import MpesaTransaction, SmsMessage, SyncQueue

__all__ = [
    "Group", "GroupSettings", "User", "Session", "AuditLog",
    "Member", "NextOfKin", "Beneficiary", "Document",
    "Account", "LedgerEntry", "Contribution", "Receipt", "Expense",
    "Loan", "Guarantor", "Schedule", "Repayment", "Penalty",
    "Meeting", "Attendance", "Fine", "WelfareClaim", "Rotation", "Dividend",
    "MpesaTransaction", "SmsMessage", "SyncQueue",
]