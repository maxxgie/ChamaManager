"""Desktop entry point.

Run: python -m desktop.main
"""
from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from desktop.db import init_db, SessionLocal
from desktop.ui.login import LoginDialog
from desktop.ui.main_window import MainWindow
from server.models.identity import Group


def run() -> int:
    init_db()
    app = QApplication(sys.argv)

    # Ensure at least one group and an admin exist for first run.
    session = SessionLocal()
    try:
        if session.query(Group).count() == 0:
            from server.core.security import Role, hash_password
            from server.models.identity import GroupSettings, User

            g = Group(name="My Chama")
            session.add(g)
            session.flush()
            session.add(GroupSettings(group_id=g.id))
            session.add(User(group_id=g.id, username="admin",
                             password_hash=hash_password("admin"), role=Role.ADMIN))
            session.commit()
        group = session.query(Group).first()
        group_id = group.id
    finally:
        session.close()

    login = LoginDialog()
    if login.exec() != LoginDialog.Accepted:
        return 0

    window = MainWindow(SessionLocal(), login.user, group_id)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(run())