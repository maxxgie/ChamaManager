"""Sync endpoint for offline changes."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from server.api.deps import get_actor
from server.core.db import get_session
from server.services.sync import SyncService

router = APIRouter(prefix="/api", tags=["sync"])


class SyncIn(BaseModel):
    device_id: str
    changes: list[dict]


@router.post("/sync")
def sync(body: SyncIn, current=Depends(get_actor),
         session: Session = Depends(get_session)):
    result = SyncService(session).push(body.device_id, body.changes)
    session.commit()
    return {
        "accepted": result.accepted,
        "rejected": result.rejected,
        "conflicts": result.conflicts,
    }