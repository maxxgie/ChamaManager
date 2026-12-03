"""Security primitives: password hashing and role/permission model.

Roles are enforced in the service layer via RoleGuard, never only in the UI.
"""
from __future__ import annotations

import enum
from dataclasses import dataclass

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(stored: str, password: str) -> bool:
    try:
        return _hasher.verify(stored, password)
    except VerifyMismatchError:
        return False


class Role(str, enum.Enum):
    ADMIN = "ADMIN"
    TREASURER = "TREASURER"
    SECRETARY = "SECRETARY"
    AUDITOR = "AUDITOR"
    MEMBER = "MEMBER"


# Capability matrix derived from the requirements "Overview and users" table.
# Each role lists the capabilities it is allowed to perform.
CAPABILITIES: dict[Role, frozenset[str]] = {
    Role.ADMIN: frozenset(
        {
            "users.manage", "settings.manage", "rules.manage", "backups.manage",
            "loans.approve", "payouts.approve", "reports.view", "audit.view",
            "members.manage", "contributions.record", "loans.manage",
            "expenses.manage", "meetings.manage", "dividends.post",
        }
    ),
    Role.TREASURER: frozenset(
        {
            "contributions.record", "loans.manage", "loans.approve",
            "expenses.manage", "reconcile", "reports.view", "payouts.manage",
            "dividends.post", "members.view",
        }
    ),
    Role.SECRETARY: frozenset(
        {
            "members.manage", "meetings.manage", "attendance.manage",
            "reports.view",
        }
    ),
    Role.AUDITOR: frozenset({"reports.view", "audit.view", "members.view"}),
    Role.MEMBER: frozenset({"statement.view.own", "loans.apply", "payments.pay"}),
}


class PermissionError_(Exception):
    """Raised when a role lacks a required capability."""


@dataclass(frozen=True)
class Actor:
    """The acting user for a request (subset of a user row)."""

    id: int
    role: Role
    member_id: int | None = None


class RoleGuard:
    """Stateless guard used by services to enforce capabilities."""

    @staticmethod
    def has(role: Role, capability: str) -> bool:
        return capability in CAPABILITIES.get(role, frozenset())

    @classmethod
    def require(cls, actor: Actor, capability: str) -> None:
        if not cls.has(actor.role, capability):
            raise PermissionError_(
                f"Role {actor.role.value} cannot perform {capability}"
            )

    @classmethod
    def require_not_self(cls, actor: Actor, approver_member_id: int | None) -> None:
        """Nobody approves their own loan or payout."""
        if approver_member_id is not None and actor.member_id == approver_member_id:
            raise PermissionError_("You cannot approve your own request")