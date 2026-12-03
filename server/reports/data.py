"""Report data collectors.

Each builder returns a Report(title, headers, rows) computed from the ledger
and records. Rows are lists of strings/ints so both PDF and Excel renderers can
consume them uniformly. Money is formatted in KES from integer cents.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from server.models.activities import Attendance, Fine, Meeting
from server.models.integration import MpesaTransaction
from server.models.loans import Loan
from server.models.members import Member
from server.models.money import Account, Contribution, LedgerEntry


@dataclass
class Report:
    title: str
    headers: list[str]
    rows: list[list] = field(default_factory=list)


def kes(cents: int) -> str:
    return f"{cents / 100:,.2f}"


REPORT_NAMES = [
    "member_statement", "monthly_summary", "cashbook", "trial_balance",
    "income_expenditure", "loan_book", "arrears", "defaulters", "fines",
    "attendance", "mpesa_reconciliation",
]


def _member_statement(session: Session, group_id: int, member_id: int) -> Report:
    m = session.get(Member, member_id)
    rows = []
    contribs = session.scalars(
        select(Contribution).where(Contribution.member_id == member_id)
        .order_by(Contribution.id)
    )
    for c in contribs:
        rows.append([c.period, "Contribution", kes(c.amount_cents), c.method,
                     c.receipt_no])
    return Report(
        title=f"Member Statement - {m.name if m else member_id}",
        headers=["Period", "Type", "Amount (KES)", "Method", "Receipt"],
        rows=rows,
    )


def _monthly_summary(session: Session, group_id: int) -> Report:
    rows = []
    periods = session.scalars(
        select(Contribution.period).where(
            Contribution.member_id.in_(
                select(Member.id).where(Member.group_id == group_id)
            )
        ).distinct()
    )
    for period in sorted(periods):
        total = session.scalar(
            select(func.coalesce(func.sum(Contribution.amount_cents), 0)).where(
                Contribution.period == period,
                Contribution.member_id.in_(
                    select(Member.id).where(Member.group_id == group_id)
                ),
            )
        )
        rows.append([period, kes(int(total))])
    return Report("Monthly Summary", ["Period", "Contributions (KES)"], rows)


def _cashbook(session: Session, group_id: int) -> Report:
    rows = []
    entries = session.execute(
        select(LedgerEntry, Account)
        .join(Account, Account.id == LedgerEntry.account_id)
        .where(Account.group_id == group_id)
        .order_by(LedgerEntry.id)
    )
    for entry, acct in entries:
        rows.append([entry.txn_id[:8], acct.code, kes(entry.debit_cents),
                     kes(entry.credit_cents)])
    return Report("Cashbook", ["Txn", "Account", "Debit (KES)", "Credit (KES)"], rows)


def _trial_balance(session: Session, group_id: int) -> Report:
    rows = []
    accounts = session.scalars(select(Account).where(Account.group_id == group_id))
    for acct in accounts:
        debit = session.scalar(
            select(func.coalesce(func.sum(LedgerEntry.debit_cents), 0)).where(
                LedgerEntry.account_id == acct.id
            )
        )
        credit = session.scalar(
            select(func.coalesce(func.sum(LedgerEntry.credit_cents), 0)).where(
                LedgerEntry.account_id == acct.id
            )
        )
        rows.append([acct.code, acct.name, kes(int(debit)), kes(int(credit))])
    return Report("Trial Balance",
                  ["Code", "Account", "Debit (KES)", "Credit (KES)"], rows)


def _income_expenditure(session: Session, group_id: int) -> Report:
    rows = []
    accounts = session.scalars(
        select(Account).where(Account.group_id == group_id,
                              Account.kind.in_(("INCOME", "EXPENSE")))
    )
    for acct in accounts:
        debit = int(session.scalar(
            select(func.coalesce(func.sum(LedgerEntry.debit_cents), 0)).where(
                LedgerEntry.account_id == acct.id)) or 0)
        credit = int(session.scalar(
            select(func.coalesce(func.sum(LedgerEntry.credit_cents), 0)).where(
                LedgerEntry.account_id == acct.id)) or 0)
        amount = credit - debit if acct.kind == "INCOME" else debit - credit
        rows.append([acct.name, acct.kind, kes(amount)])
    return Report("Income and Expenditure",
                  ["Account", "Kind", "Amount (KES)"], rows)


def _loan_book(session: Session, group_id: int) -> Report:
    rows = []
    loans = session.scalars(select(Loan).where(Loan.group_id == group_id))
    for loan in loans:
        rows.append([loan.id, loan.member_id, kes(loan.principal_cents),
                     loan.method, loan.status])
    return Report("Loan Book",
                  ["Loan", "Member", "Principal (KES)", "Method", "Status"], rows)


def _arrears(session: Session, group_id: int) -> Report:
    # Arrears = due - paid; here approximated as outstanding loan principal.
    rows = []
    loans = session.scalars(select(Loan).where(Loan.group_id == group_id,
                                               Loan.status != "PAID"))
    for loan in loans:
        rows.append([loan.id, loan.member_id, kes(loan.principal_cents)])
    return Report("Arrears", ["Loan", "Member", "Outstanding (KES)"], rows)


def _defaulters(session: Session, group_id: int) -> Report:
    rows = []
    loans = session.scalars(select(Loan).where(Loan.group_id == group_id,
                                               Loan.status == "DEFAULTED"))
    for loan in loans:
        rows.append([loan.id, loan.member_id, kes(loan.principal_cents)])
    return Report("Defaulters", ["Loan", "Member", "Principal (KES)"], rows)


def _fines(session: Session, group_id: int) -> Report:
    rows = []
    fines = session.scalars(select(Fine).where(Fine.group_id == group_id))
    for f in fines:
        rows.append([f.member_id, f.reason, kes(f.amount_cents), f.status])
    return Report("Fines", ["Member", "Reason", "Amount (KES)", "Status"], rows)


def _attendance(session: Session, group_id: int) -> Report:
    rows = []
    meetings = session.scalars(select(Meeting).where(Meeting.group_id == group_id))
    for mt in meetings:
        present = session.scalar(
            select(func.count(Attendance.id)).where(
                Attendance.meeting_id == mt.id, Attendance.present.is_(True)
            )
        )
        rows.append([mt.date.isoformat(), int(present or 0)])
    return Report("Attendance", ["Meeting Date", "Present"], rows)


def _mpesa_reconciliation(session: Session, group_id: int) -> Report:
    rows = []
    txns = session.scalars(
        select(MpesaTransaction).where(MpesaTransaction.type.in_(("STK", "C2B")))
    )
    for t in txns:
        rows.append([t.receipt_no, t.phone, kes(t.amount_cents), t.status,
                     "posted" if t.posted else "unmatched"])
    return Report("M-Pesa Reconciliation",
                  ["Receipt", "Phone", "Amount (KES)", "Status", "Matched"], rows)


_BUILDERS = {
    "member_statement": _member_statement,
    "monthly_summary": _monthly_summary,
    "cashbook": _cashbook,
    "trial_balance": _trial_balance,
    "income_expenditure": _income_expenditure,
    "loan_book": _loan_book,
    "arrears": _arrears,
    "defaulters": _defaulters,
    "fines": _fines,
    "attendance": _attendance,
    "mpesa_reconciliation": _mpesa_reconciliation,
}


def build_report(session: Session, group_id: int, name: str,
                 member_id: int | None = None) -> Report:
    if name not in _BUILDERS:
        raise ValueError(f"unknown report: {name}")
    if name == "member_statement":
        if member_id is None:
            raise ValueError("member_statement requires member_id")
        return _member_statement(session, group_id, member_id)
    return _BUILDERS[name](session, group_id)