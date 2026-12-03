"""Loan lifecycle: apply, approve, disburse, repay, reschedule, write-off.

All interest is integer cents via server.services.money. Repayment allocation
order is penalties -> interest -> principal. Nobody approves their own loan.
"""
from __future__ import annotations

import json
import uuid
from dataclasses import dataclass
from datetime import date

from sqlalchemy.orm import Session

from server.models.loans import Loan, Penalty, Repayment, Schedule
from server.models.money import Expense  # noqa: F401  (kept for module cohesion)
from server.services.accounts import ensure_accounts
from server.services.ledger import LedgerService, Posting
from server.services.money import (
    allocate_repayment_cents,
    flat_interest_cents,
    reducing_month_interest_cents,
)


class LoanError(Exception):
    pass


def add_months(d: date, months: int) -> date:
    """Add months to a date, clamping the day to the target month length."""
    month_index = d.month - 1 + months
    year = d.year + month_index // 12
    month = month_index % 12 + 1
    # day clamp
    for day in (d.day, 30, 29, 28):
        try:
            return date(year, month, day)
        except ValueError:
            continue
    return date(year, month, 28)


@dataclass(frozen=True)
class ScheduleRow:
    due_no: int
    due_date: date
    principal_due_cents: int
    interest_due_cents: int


class LoanService:
    def __init__(self, session: Session):
        self.session = session
        self.ledger = LedgerService(session)

    # ---- application & approval -------------------------------------------
    def apply(
        self,
        group_id: int,
        member_id: int,
        principal_cents: int,
        rate_bp: int,
        method: str,
        term_months: int,
        product: str = "STANDARD",
    ) -> Loan:
        if principal_cents <= 0:
            raise LoanError("principal must be positive")
        if method not in ("FLAT", "REDUCING"):
            raise LoanError("invalid interest method")
        if term_months <= 0:
            raise LoanError("term must be positive")
        loan = Loan(
            group_id=group_id,
            member_id=member_id,
            principal_cents=principal_cents,
            rate_bp=rate_bp,
            method=method,
            term_months=term_months,
            product=product,
            status="PENDING",
        )
        self.session.add(loan)
        self.session.flush()
        return loan

    def approve(self, loan: Loan, approver_user_id: int,
                applicant_member_id: int | None) -> Loan:
        if loan.status != "PENDING":
            raise LoanError("only pending loans can be approved")
        if applicant_member_id is not None and approver_user_id == applicant_member_id:
            raise LoanError("you cannot approve your own loan")
        loan.status = "APPROVED"
        loan.approved_by = approver_user_id
        self.session.flush()
        return loan

    # ---- disbursement ------------------------------------------------------
    def disburse(self, loan: Loan, created_by: int,
                 available_cash_cents: int) -> str:
        if loan.status != "APPROVED":
            raise LoanError("only approved loans can be disbursed")
        if loan.principal_cents > available_cash_cents:
            raise LoanError("insufficient cash to disburse loan")
        accounts = ensure_accounts(self.session, loan.group_id)
        txn_id = uuid.uuid4().hex
        self.ledger.post(
            txn_id,
            [
                Posting(account_id=accounts["LOANS"], debit_cents=loan.principal_cents),
                Posting(account_id=accounts["CASH"], credit_cents=loan.principal_cents),
            ],
            created_by=created_by,
        )
        loan.status = "DISBURSED"
        loan.disbursed_txn_id = txn_id
        self._generate_schedule(loan)
        self.session.flush()
        return txn_id

    def _generate_schedule(self, loan: Loan) -> list[ScheduleRow]:
        rows: list[ScheduleRow] = []
        if loan.method == "FLAT":
            total_interest = flat_interest_cents(
                loan.principal_cents, loan.rate_bp, loan.term_months
            )
            per_interest = total_interest // loan.term_months
            remainder = total_interest - per_interest * loan.term_months
            principal_per = loan.principal_cents // loan.term_months
            principal_remainder = loan.principal_cents - principal_per * loan.term_months
        else:
            per_interest = 0
            remainder = 0
            principal_per = 0
            principal_remainder = 0

        outstanding = loan.principal_cents
        start = date.today()
        for i in range(1, loan.term_months + 1):
            if loan.method == "FLAT":
                interest_due = per_interest + (remainder if i == 1 else 0)
                principal_due = principal_per + (principal_remainder if i == 1 else 0)
            else:
                interest_due = reducing_month_interest_cents(outstanding, loan.rate_bp)
                principal_due = principal_per
                if i == loan.term_months:
                    principal_due = outstanding
            outstanding -= principal_due
            due = add_months(start, i)
            rows.append(ScheduleRow(i, due, principal_due, interest_due))
            self.session.add(
                Schedule(
                    loan_id=loan.id,
                    due_no=i,
                    due_date=due,
                    principal_due_cents=principal_due,
                    interest_due_cents=interest_due,
                    paid_cents=0,
                )
            )
        return rows

    # ---- repayment ---------------------------------------------------------
    def repay(self, loan: Loan, amount_cents: int, created_by: int,
              available_cash_cents: int) -> dict[str, int]:
        if loan.status not in ("DISBURSED", "IN_ARREARS", "DEFAULTED"):
            raise LoanError("loan is not active")
        if amount_cents <= 0:
            raise LoanError("repayment must be positive")

        penalty_balance = self._open_penalty_cents(loan.id)
        interest_balance = self._interest_balance_cents(loan)
        principal_balance = self._principal_balance_cents(loan)

        alloc = allocate_repayment_cents(
            amount_cents, penalty_balance, interest_balance, principal_balance
        )

        accounts = ensure_accounts(self.session, loan.group_id)
        txn_id = uuid.uuid4().hex
        # Member pays cash in; cash asset increases (debit); loan-related
        # income/receivable accounts decrease (credit).
        self.ledger.post(
            txn_id,
            [
                Posting(account_id=accounts["CASH"], debit_cents=amount_cents),
                Posting(
                    account_id=accounts["PENALTY"],
                    credit_cents=alloc["penalty"],
                ),
                Posting(
                    account_id=accounts["INTEREST"],
                    credit_cents=alloc["interest"],
                ),
                Posting(
                    account_id=accounts["LOANS"],
                    credit_cents=alloc["principal"],
                ),
                # Any overpayment sits as a member credit (savings).
                Posting(
                    account_id=accounts["SAVINGS"],
                    credit_cents=alloc["overpayment"],
                ),
            ],
            created_by=created_by,
        )
        # The cash debit must equal the sum of credits for the ledger to balance;
        # overpayment is part of amount_cents so it balances automatically.
        self._apply_repayment_to_schedule(loan, alloc)
        self.session.add(
            Repayment(
                loan_id=loan.id,
                amount_cents=amount_cents,
                allocation_json=json.dumps(
                    {k: alloc[k] for k in ("penalty", "interest", "principal", "overpayment")}
                ),
                txn_id=txn_id,
            )
        )
        self._refresh_loan_status(loan)
        self.session.flush()
        return alloc

    def _apply_repayment_to_schedule(self, loan: Loan, alloc: dict[str, int]) -> None:
        remaining_interest = alloc["interest"]
        remaining_principal = alloc["principal"]
        for sched in sorted(loan.schedules, key=lambda s: s.due_no):
            if remaining_interest <= 0 and remaining_principal <= 0:
                break
            unpaid_interest = sched.interest_due_cents - sched.paid_cents
            pay_i = min(remaining_interest, max(0, unpaid_interest))
            sched.paid_cents += pay_i
            remaining_interest -= pay_i
            unpaid_principal = sched.principal_due_cents
            pay_p = min(remaining_principal, max(0, unpaid_principal))
            sched.paid_cents += pay_p
            remaining_principal -= pay_p

    def _open_penalty_cents(self, loan_id: int) -> int:
        total = 0
        for p in self.session.query(Penalty).filter_by(loan_id=loan_id, status="OPEN"):
            total += p.amount_cents
        return total

    def _interest_balance_cents(self, loan: Loan) -> int:
        total_interest_due = sum(s.interest_due_cents for s in loan.schedules)
        return total_interest_due - self._schedule_paid_interest(loan)

    def _schedule_paid_interest(self, loan: Loan) -> int:
        # paid_cents aggregates both; approximate interest paid by allocation order.
        # For exactness we recompute from repayments' interest allocation.
        total_interest_paid = 0
        for r in self.session.query(Repayment).filter_by(loan_id=loan.id):
            total_interest_paid += json.loads(r.allocation_json)["interest"]
        return total_interest_paid

    def _principal_balance_cents(self, loan: Loan) -> int:
        total_principal_paid = 0
        for r in self.session.query(Repayment).filter_by(loan_id=loan.id):
            total_principal_paid += json.loads(r.allocation_json)["principal"]
        return loan.principal_cents - total_principal_paid

    def _refresh_loan_status(self, loan: Loan) -> None:
        if self._principal_balance_cents(loan) <= 0 and self._interest_balance_cents(loan) <= 0:
            loan.status = "PAID"
        else:
            loan.status = "DISBURSED"

    # ---- reschedule & write-off -------------------------------------------
    def reschedule(self, loan: Loan, new_first_due: date) -> None:
        if loan.status not in ("DISBURSED", "IN_ARREARS", "DEFAULTED"):
            raise LoanError("loan is not active")
        for sched in sorted(loan.schedules, key=lambda s: s.due_no):
            offset = sched.due_no - 1
            sched.due_date = add_months(new_first_due, offset)
        self.session.flush()

    def write_off(self, loan: Loan, reason: str, created_by: int) -> str:
        if not reason:
            raise LoanError("write-off requires a reason")
        balance = self._principal_balance_cents(loan) + self._interest_balance_cents(loan)
        accounts = ensure_accounts(self.session, loan.group_id)
        txn_id = uuid.uuid4().hex
        self.ledger.post(
            txn_id,
            [
                Posting(account_id=accounts["EXPENSE"], debit_cents=balance),
                Posting(account_id=accounts["LOANS"], credit_cents=balance),
            ],
            created_by=created_by,
        )
        loan.status = "WRITTEN_OFF"
        self.session.flush()
        return txn_id