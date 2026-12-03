"""Shared pytest fixtures: fresh in-memory database per test."""
from __future__ import annotations

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from server.core.db import Base
import server.models  # noqa: F401  (register tables)


@pytest.fixture()
def session():
    engine = create_engine("sqlite:///:memory:", future=True)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, future=True)
    s = Session()
    try:
        yield s
    finally:
        s.close()
        engine.dispose()


@pytest.fixture()
def group(session):
    from server.models.identity import Group, GroupSettings

    g = Group(name="Test Chama")
    session.add(g)
    session.flush()
    session.add(GroupSettings(group_id=g.id, contribution_amount_cents=500000))
    session.flush()
    return g


@pytest.fixture()
def member(session, group):
    from server.models.members import Member

    m = Member(group_id=group.id, national_id="12345678", name="Jane Member",
               phone="0712345678")
    session.add(m)
    session.flush()
    return m