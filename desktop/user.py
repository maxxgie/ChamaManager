"""Lightweight, session-independent user identity for the desktop UI.

The login dialog loads a User inside a short-lived session; once that session
closes the ORM instance is detached. Screens only need these primitives, so we
snapshot them into this dataclass to avoid DetachedInstanceError.
"""
from __future__ import annotations

from dataclasses import dataclass

from server.core.security import Role


@dataclass(frozen=True)
class DesktopUser:
    id: int
    role: Role
    member_id: int | None
    group_id: int