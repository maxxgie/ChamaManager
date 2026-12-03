"""Role capability enforcement tests (NFR3: role check on every action)."""
import pytest

from server.core.security import (
    Actor,
    CAPABILITIES,
    PermissionError_,
    Role,
    RoleGuard,
    hash_password,
    verify_password,
)


def test_password_hash_roundtrip():
    h = hash_password("s3cret!")
    assert verify_password(h, "s3cret!")
    assert not verify_password(h, "wrong")


def test_admin_can_manage_users():
    RoleGuard.require(Actor(id=1, role=Role.ADMIN), "users.manage")


def test_treasurer_cannot_change_rules():
    with pytest.raises(PermissionError_):
        RoleGuard.require(Actor(id=2, role=Role.TREASURER), "rules.manage")


def test_secretary_cannot_post_money():
    with pytest.raises(PermissionError_):
        RoleGuard.require(Actor(id=3, role=Role.SECRETARY), "contributions.record")


def test_auditor_is_read_only():
    actor = Actor(id=4, role=Role.AUDITOR)
    RoleGuard.require(actor, "audit.view")
    with pytest.raises(PermissionError_):
        RoleGuard.require(actor, "contributions.record")


def test_member_can_view_own_statement_only():
    actor = Actor(id=5, role=Role.MEMBER, member_id=9)
    RoleGuard.require(actor, "statement.view.own")
    with pytest.raises(PermissionError_):
        RoleGuard.require(actor, "audit.view")


def test_no_self_approval():
    actor = Actor(id=1, role=Role.ADMIN, member_id=9)
    with pytest.raises(PermissionError_):
        RoleGuard.require_not_self(actor, approver_member_id=9)
    # different member is fine
    RoleGuard.require_not_self(actor, approver_member_id=10)


def test_every_role_has_capabilities():
    for role in Role:
        assert isinstance(CAPABILITIES[role], frozenset)