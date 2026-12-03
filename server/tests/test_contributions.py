"""Service-level tests: contributions post balanced ledger entries."""
import pytest

from server.services.contributions import ContributionError, ContributionService
from server.services.ledger import LedgerService


def test_contribution_balances_ledger(session, group, member):
    svc = ContributionService(session)
    result = svc.record(group.id, member.id, 500_000, "2026-01", "CASH", created_by=1)
    session.commit()

    debit, credit = LedgerService(session).txn_balances(result.txn_id)
    assert debit == credit == 500_000
    assert result.receipt_no.startswith(f"RCP-{group.id}-")


def test_duplicate_reference_rejected(session, group, member):
    svc = ContributionService(session)
    svc.record(group.id, member.id, 500_000, "2026-01", "MPESA", created_by=1,
               reference="QAB123")
    with pytest.raises(ContributionError):
        svc.record(group.id, member.id, 500_000, "2026-01", "MPESA", created_by=1,
                   reference="QAB123")


def test_non_positive_amount_rejected(session, group, member):
    svc = ContributionService(session)
    with pytest.raises(ContributionError):
        svc.record(group.id, member.id, 0, "2026-01", "CASH", created_by=1)


def test_available_cash_increases(session, group, member):
    svc = ContributionService(session)
    svc.record(group.id, member.id, 500_000, "2026-01", "CASH", created_by=1)
    session.commit()
    assert LedgerService(session).fund_balance_cents(group.id, "GENERAL") == 500_000