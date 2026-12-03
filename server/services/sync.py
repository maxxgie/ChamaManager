"""Offline sync.

The desktop app records offline, then exchanges changes via /sync. The server
confirms money postings and flags conflicts; nothing is silently merged.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from server.models.integration import SyncQueue
from server.services.contributions import ContributionError, ContributionService


class SyncError(Exception):
    pass


@dataclass
class SyncResult:
    accepted: list[dict] = field(default_factory=list)
    rejected: list[dict] = field(default_factory=list)
    conflicts: list[dict] = field(default_factory=list)


class SyncService:
    """Processes queued offline changes.

    Each change is a dict: {kind, payload, ...}. Money kinds are posted through
    the same services as online actions, so the ledger stays authoritative.
    """

    def __init__(self, session: Session):
        self.session = session

    def push(self, device_id: str, changes: list[dict]) -> SyncResult:
        result = SyncResult()
        for change in changes:
            kind = change.get("kind")
            payload = change.get("payload", {})
            queue = SyncQueue(
                device_id=device_id,
                payload=json.dumps(change),
                status="PENDING",
            )
            try:
                if kind == "contribution":
                    self._contribution(payload, change)
                    queue.status = "APPLIED"
                    result.accepted.append(change)
                else:
                    queue.status = "UNSUPPORTED"
                    result.rejected.append({**change, "reason": "unsupported kind"})
            except (ContributionError, SyncError) as e:
                queue.status = "REJECTED"
                queue.conflicts = str(e)
                result.rejected.append({**change, "reason": str(e)})
            self.session.add(queue)
        self.session.flush()
        return result

    def _contribution(self, payload: dict, change: dict) -> None:
        required = {"group_id", "member_id", "amount_cents", "period", "method",
                    "created_by"}
        missing = required - payload.keys()
        if missing:
            raise SyncError(f"missing fields: {sorted(missing)}")
        ContributionService(self.session).record(
            payload["group_id"], payload["member_id"], payload["amount_cents"],
            payload["period"], payload["method"], payload["created_by"],
            reference=payload.get("reference"),
        )

    def pending(self, device_id: str | None = None) -> list[SyncQueue]:
        stmt = select(SyncQueue).where(SyncQueue.status == "PENDING")
        if device_id:
            stmt = stmt.where(SyncQueue.device_id == device_id)
        return list(self.session.scalars(stmt))