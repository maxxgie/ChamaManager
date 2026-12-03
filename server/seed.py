"""Seed sample data for demos and acceptance testing.

Run: python -m server.seed
Creates a demo group, an admin, members and opening balances, then prints totals
so officials can verify the ledger balances.
"""
from __future__ import annotations

from server.core.db import SessionLocal, engine
from server.core.db import Base
import server.models  # noqa: F401
from server.core.security import Role, hash_password
from server.models.identity import Group, GroupSettings, User
from server.models.members import Member
from server.services.contributions import ContributionService
from server.services.ledger import LedgerService


def main() -> None:
    Base.metadata.create_all(engine)
    session = SessionLocal()
    try:
        if session.query(Group).count() > 0:
            print("Sample data already present; skipping.")
            return

        group = Group(name="Demo Chama")
        session.add(group)
        session.flush()
        session.add(GroupSettings(group_id=group.id, contribution_amount_cents=500_000,
                                  loan_limit_cents=5_000_000, monthly_rate_bp=200))
        session.add(User(group_id=group.id, username="admin",
                         password_hash=hash_password("admin"), role=Role.ADMIN))
        session.add(User(group_id=group.id, username="treasurer",
                         password_hash=hash_password("treasurer"), role=Role.TREASURER))

        names = ["Amina Otieno", "Brian Kamau", "Cynthia Njeri", "David Mwangi"]
        members = []
        for i, name in enumerate(names, start=1):
            m = Member(group_id=group.id, national_id=f"ID{i:08d}", name=name,
                       phone=f"07{i:08d}")
            session.add(m)
            members.append(m)
        session.flush()

        cs = ContributionService(session)
        for m in members:
            cs.record(group.id, m.id, 500_000, "2026-01", "CASH", created_by=2)
        session.commit()

        cash = LedgerService(session).fund_balance_cents(group.id, "GENERAL")
        print(f"Seeded group '{group.name}' with {len(members)} members.")
        print(f"Available cash (KES): {cash/100:,.2f}")
        print("Login: admin/admin or treasurer/treasurer")
    finally:
        session.close()


if __name__ == "__main__":
    main()