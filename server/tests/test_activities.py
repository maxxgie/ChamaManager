"""Activity tests: fines, welfare, expenses, payouts respect cash and ledger."""
import pytest

from server.services.activities import (
    ActivityError,
    ExpenseService,
    FineService,
    PayoutService,
    WelfareService,
)
from server.services.contributions import ContributionService
from server.services.ledger import LedgerService


def _fund(session, group, member, cents=1_000_000):
    ContributionService(session).record(group.id, member.id, cents, "2026-01",
                                        "CASH", created_by=1)
    session.commit()


def test_fine_pay_balances(session, group, member):
    fs = FineService(session)
    f = fs.create(group.id, member.id, "LATE", 20_000)
    txn = fs.pay(f.id, created_by=1)
    session.commit()
    debit, credit = LedgerService(session).txn_balances(txn)
    assert debit == credit == 20_000
    assert f.status == "PAID"


def test_fine_waive_requires_reason(session, group, member):
    fs = FineService(session)
    f = fs.create(group.id, member.id, "ABSENT", 20_000)
    with pytest.raises(ActivityError):
        fs.waive(f.id, reason="")
    fs.waive(f.id, reason="hardship")
    assert f.status == "WAIVED"


def test_welfare_insufficient_cash(session, group, member):
    _fund(session, group, member, 100_000)
    ws = WelfareService(session)
    c = ws.claim(group.id, member.id, 500_000)
    with pytest.raises(ActivityError):
        ws.pay(c.id, created_by=1, available_cash_cents=100_000)


def test_expense_reduces_cash(session, group, member):
    _fund(session, group, member, 1_000_000)
    before = LedgerService(session).fund_balance_cents(group.id, "GENERAL")
    es = ExpenseService(session)
    e = es.record(group.id, "supplies", 200_000, created_by=1,
                  available_cash_cents=before)
    session.commit()
    after = LedgerService(session).fund_balance_cents(group.id, "GENERAL")
    assert after == before - 200_000
    debit, credit = LedgerService(session).txn_balances(e.txn_id)
    assert debit == credit == 200_000


def test_payout_respects_cash(session, group, member):
    _fund(session, group, member, 100_000)
    ps = PayoutService(session)
    r = ps.schedule(group.id, member.id, round_no=1, amount_cents=500_000)
    with pytest.raises(ActivityError):
        ps.pay(r.id, created_by=1, available_cash_cents=100_000)