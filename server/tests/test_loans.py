"""Loan tests: schedule matches hand calc; repayment allocation; self-approval."""
import pytest

from server.services.dividends import DividendService
from server.services.ledger import LedgerService
from server.services.loans import LoanError, LoanService
from server.services.money import flat_interest_cents


def _make_loan(session, group, member, principal=1_000_000, rate=200, term=6,
               method="FLAT"):
    svc = LoanService(session)
    loan = svc.apply(group.id, member.id, principal, rate, method, term)
    svc.approve(loan, approver_user_id=99, applicant_member_id=member.id)
    txn = svc.disburse(loan, created_by=99,
                       available_cash_cents=10_000_000)
    session.commit()
    return svc, loan, txn


def test_flat_schedule_totals(session, group, member):
    svc, loan, _ = _make_loan(session, group, member)
    total_interest = sum(s.interest_due_cents for s in loan.schedules)
    assert total_interest == flat_interest_cents(1_000_000, 200, 6)
    total_principal = sum(s.principal_due_cents for s in loan.schedules)
    assert total_principal == 1_000_000
    assert len(loan.schedules) == 6


def test_disbursement_balances(session, group, member):
    svc, loan, txn = _make_loan(session, group, member)
    debit, credit = LedgerService(session).txn_balances(txn)
    assert debit == credit == 1_000_000


def test_repayment_applies_interest_before_principal(session, group, member):
    svc, loan, _ = _make_loan(session, group, member)
    total_interest = sum(s.interest_due_cents for s in loan.schedules)
    # pay less than total interest -> all of it goes to interest, none to principal
    amount = total_interest // 2
    alloc = svc.repay(loan, amount, created_by=99, available_cash_cents=0)
    session.commit()
    assert alloc["penalty"] == 0
    assert alloc["interest"] == amount
    assert alloc["principal"] == 0


def test_repayment_penalties_first(session, group, member):
    from server.models.loans import Penalty

    svc, loan, _ = _make_loan(session, group, member)
    session.add(Penalty(loan_id=loan.id, kind="LATE", amount_cents=30_000))
    session.flush()
    alloc = svc.repay(loan, 50_000, created_by=99, available_cash_cents=0)
    session.commit()
    assert alloc["penalty"] == 30_000
    assert alloc["interest"] == 20_000
    assert alloc["principal"] == 0


def test_loan_paid_after_full_repayment(session, group, member):
    svc, loan, _ = _make_loan(session, group, member)
    total_due = sum(s.interest_due_cents + s.principal_due_cents for s in loan.schedules)
    svc.repay(loan, total_due, created_by=99, available_cash_cents=0)
    session.commit()
    assert loan.status == "PAID"


def test_self_approval_blocked(session, group, member):
    svc = LoanService(session)
    loan = svc.apply(group.id, member.id, 100_000, 200, "FLAT", 6)
    with pytest.raises(LoanError):
        svc.approve(loan, approver_user_id=member.id,
                    applicant_member_id=member.id)


def test_disburse_insufficient_cash(session, group, member):
    svc = LoanService(session)
    loan = svc.apply(group.id, member.id, 100_000, 200, "FLAT", 6)
    svc.approve(loan, approver_user_id=99, applicant_member_id=member.id)
    with pytest.raises(LoanError):
        svc.disburse(loan, created_by=99, available_cash_cents=50_000)


def test_reducing_schedule_last_principal_clears(session, group, member):
    svc, loan, _ = _make_loan(session, group, member, method="REDUCING")
    total_principal = sum(s.principal_due_cents for s in loan.schedules)
    assert total_principal == 1_000_000