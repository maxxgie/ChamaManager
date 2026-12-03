"""Sync tests: offline contribution applied; unsupported kinds rejected."""
from sqlalchemy import select

from server.models.integration import SyncQueue
from server.models.money import Contribution
from server.services.sync import SyncService


def test_sync_applies_contribution(session, group, member):
    svc = SyncService(session)
    changes = [{
        "kind": "contribution",
        "payload": {
            "group_id": group.id, "member_id": member.id, "amount_cents": 500_000,
            "period": "2026-01", "method": "CASH", "created_by": 1,
        },
    }]
    result = svc.push("device-1", changes)
    session.commit()
    assert len(result.accepted) == 1
    assert len(list(session.scalars(select(Contribution)))) == 1


def test_sync_rejects_unsupported(session, group):
    svc = SyncService(session)
    result = svc.push("device-1", [{"kind": "unknown", "payload": {}}])
    session.commit()
    assert len(result.rejected) == 1
    assert result.rejected[0]["reason"] == "unsupported kind"


def test_sync_missing_fields_rejected(session, group, member):
    svc = SyncService(session)
    result = svc.push("device-1", [{
        "kind": "contribution",
        "payload": {"group_id": group.id, "member_id": member.id},
    }])
    session.commit()
    assert len(result.rejected) == 1


def test_sync_queue_records_status(session, group, member):
    svc = SyncService(session)
    svc.push("device-1", [{
        "kind": "contribution",
        "payload": {
            "group_id": group.id, "member_id": member.id, "amount_cents": 500_000,
            "period": "2026-01", "method": "CASH", "created_by": 1,
        },
    }])
    session.commit()
    rows = list(session.scalars(select(SyncQueue)))
    assert rows[0].status == "APPLIED"