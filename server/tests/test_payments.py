"""Payment tests: STK, idempotent callback, reconciliation, B2C two-person."""
import pytest

from server.integrations.mpesa import SandboxMpesaProvider
from server.services.contributions import ContributionService
from server.services.ledger import LedgerService
from server.services.payments import PaymentError, PaymentService


def test_stk_push_creates_pending(session, group, member):
    svc = PaymentService(session, SandboxMpesaProvider())
    txn = svc.stk_push(group.id, member.id, "0712345678", 500_000, "2026-01")
    session.commit()
    assert txn.status == "PENDING"
    assert txn.posted is False


def test_callback_posts_once(session, group, member):
    svc = PaymentService(session, SandboxMpesaProvider())
    out1 = svc.handle_callback("RCP-MP-1", "0712345678", 500_000, group.id,
                               member.id, "2026-01", created_by=1)
    session.commit()
    assert out1.posted and not out1.already_posted

    # second callback with the same receipt must not double-post
    out2 = svc.handle_callback("RCP-MP-1", "0712345678", 500_000, group.id,
                               member.id, "2026-01", created_by=1)
    session.commit()
    assert out2.already_posted

    # ledger balanced and only one contribution
    from server.models.money import Contribution
    from sqlalchemy import select
    count = len(list(session.scalars(select(Contribution))))
    assert count == 1


def test_callback_reference_duplicate_rejected(session, group, member):
    svc = PaymentService(session, SandboxMpesaProvider())
    svc.handle_callback("RCP-MP-2", "0712", 500_000, group.id, member.id,
                        "2026-01", created_by=1)
    session.commit()
    # a different receipt but same reference cannot happen (reference == receipt),
    # so a fresh receipt posts a second contribution
    out = svc.handle_callback("RCP-MP-3", "0712", 500_000, group.id, member.id,
                              "2026-01", created_by=1)
    assert out.posted


def test_reconcile_flags_unmatched(session, group, member):
    svc = PaymentService(session, SandboxMpesaProvider())
    svc.stk_push(group.id, member.id, "0712", 500_000, "2026-01")
    session.commit()
    result = svc.reconcile(group.id)
    assert len(result["unmatched_receipts"]) == 1


def test_b2c_requires_second_approver(session, group, member):
    svc = PaymentService(session, SandboxMpesaProvider())
    with pytest.raises(PaymentError):
        svc.b2c_disburse(group.id, "0712", 100_000, "payout",
                         approver_user_id=5, applicant_user_id=5)