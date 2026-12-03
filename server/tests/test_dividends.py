"""Dividend tests: preview math, posting balances, self-approval blocked."""
import pytest

from server.services.contributions import ContributionService
from server.services.dividends import DividendError, DividendService
from server.services.ledger import LedgerService


def _fund(session, group, members):
    cs = ContributionService(session)
    for m in members:
        cs.record(group.id, m.id, 100_000, "2026-01", "CASH", created_by=1)
    session.commit()


def test_dividend_preview_shares(session, group):
    from server.models.members import Member

    m1 = Member(group_id=group.id, national_id="1", name="A", phone="0711")
    m2 = Member(group_id=group.id, national_id="2", name="B", phone="0722")
    session.add_all([m1, m2])
    session.flush()
    _fund(session, group, [m1, m2])  # each 100000, total 200000

    svc = DividendService(session)
    preview = svc.preview(group.id, 2026, profit_cents=200_000)
    # equal savings -> equal share
    assert preview.lines[0].share_cents == 100_000
    assert preview.lines[1].share_cents == 100_000


def test_dividend_post_balances(session, group, member):
    _fund(session, group, [member])
    svc = DividendService(session)
    preview = svc.preview(group.id, 2026, profit_cents=50_000)
    txn = svc.post(group.id, preview, created_by=99,
                   applicant_member_id=None, available_cash_cents=100_000)
    session.commit()
    debit, credit = LedgerService(session).txn_balances(txn)
    assert debit == credit == 50_000


def test_dividend_self_approval_blocked(session, group, member):
    _fund(session, group, [member])
    svc = DividendService(session)
    preview = svc.preview(group.id, 2026, profit_cents=50_000)
    with pytest.raises(DividendError):
        svc.post(group.id, preview, created_by=member.id,
                 applicant_member_id=member.id, available_cash_cents=100_000)


def test_dividend_insufficient_cash(session, group, member):
    _fund(session, group, [member])
    svc = DividendService(session)
    preview = svc.preview(group.id, 2026, profit_cents=50_000)
    with pytest.raises(DividendError):
        svc.post(group.id, preview, created_by=99, applicant_member_id=None,
                 available_cash_cents=10_000)