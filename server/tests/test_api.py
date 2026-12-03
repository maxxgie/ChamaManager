"""API smoke test: full flow through the FastAPI app with TestClient."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from server.core.db import Base
import server.models  # noqa: F401
from server.main import app
from server.models.identity import Group, GroupSettings, User
from server.core.security import hash_password, Role


@pytest.fixture()
def client():
    engine = create_engine("sqlite:///:memory:", future=True,
                           connect_args={"check_same_thread": False},
                           poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, future=True)
    s = Session()
    g = Group(name="API Chama")
    s.add(g)
    s.flush()
    s.add(GroupSettings(group_id=g.id))
    admin = User(group_id=g.id, username="admin",
                 password_hash=hash_password("pw"), role=Role.ADMIN)
    s.add(admin)
    s.commit()

    from server.core.db import SessionLocal
    # monkeypatch get_session dependency to use our session
    from server.core.db import get_session

    def override():
        yield s

    app.dependency_overrides[get_session] = override
    with TestClient(app) as c:
        yield c, s, g
    app.dependency_overrides.clear()


def test_health(client):
    c, _, _ = client
    assert c.get("/health").json()["status"] == "ok"


def test_login_and_create_contribution(client):
    c, s, g = client
    # create a member directly
    from server.models.members import Member
    m = Member(group_id=g.id, national_id="999", name="X", phone="0700")
    s.add(m)
    s.commit()

    r = c.post("/api/auth/login", json={"username": "admin", "password": "pw"})
    assert r.status_code == 200
    token = r.json()["token"]
    headers = {"Authorization": f"Bearer {token}"}

    r = c.post(
        "/api/contributions",
        json={"member_id": m.id, "amount_cents": 500000, "period": "2026-01",
              "method": "CASH"},
        headers=headers,
    )
    assert r.status_code == 201
    body = r.json()
    assert body["receipt_no"].startswith("RCP-")


def test_member_cannot_record_contribution(client):
    c, s, g = client
    from server.models.members import Member
    m = Member(group_id=g.id, national_id="111", name="Y", phone="0701")
    s.add(m)
    s.flush()
    member_user = User(group_id=g.id, member_id=m.id, username="mem",
                       password_hash=hash_password("pw"), role=Role.MEMBER)
    s.add(member_user)
    s.commit()

    token = c.post("/api/auth/login",
                   json={"username": "mem", "password": "pw"}).json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    r = c.post(
        "/api/contributions",
        json={"member_id": m.id, "amount_cents": 500000, "period": "2026-01",
              "method": "CASH"},
        headers=headers,
    )
    assert r.status_code == 403