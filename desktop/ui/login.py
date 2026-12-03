"""Login dialog with lockout handling (mirrors server auth rules)."""
from __future__ import annotations

from PySide6.QtWidgets import (
    QDialog,
    QFormLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from sqlalchemy import select

from desktop.db import SessionLocal
from desktop.user import DesktopUser
from server.core.auth import issue_token
from server.core.config import settings
from server.core.security import Role, verify_password
from server.models.identity import User


class LoginDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Chama Manager - Login")
        self.user: DesktopUser | None = None
        self.token: str | None = None

        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.username = QLineEdit()
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.Password)
        form.addRow("Username", self.username)
        form.addRow("Password", self.password)
        layout.addLayout(form)

        self.button = QPushButton("Sign in")
        self.button.clicked.connect(self._attempt)
        layout.addWidget(self.button)
        self.status = QLabel("")
        layout.addWidget(self.status)
        self.setMinimumWidth(320)

    def _attempt(self):
        session = SessionLocal()
        try:
            user = session.scalar(
                select(User).where(User.username == self.username.text().strip())
            )
            if not user or not verify_password(user.password_hash, self.password.text()):
                if user:
                    user.failed_attempts += 1
                    if user.failed_attempts >= settings.max_failed_logins:
                        from datetime import datetime, timedelta, timezone

                        user.locked_until = datetime.now(timezone.utc).replace(
                            tzinfo=None
                        ) + timedelta(minutes=settings.lockout_minutes)
                    session.commit()
                QMessageBox.warning(self, "Login failed", "Invalid username or password")
                return
            from datetime import datetime, timezone

            now = datetime.now(timezone.utc).replace(tzinfo=None)
            if user.locked_until and user.locked_until > now:
                QMessageBox.warning(self, "Locked", "Account temporarily locked")
                return
            user.failed_attempts = 0
            user.locked_until = None
            self.token = issue_token(session, user)
            session.commit()
            # Snapshot primitives before the session closes (avoids detached ORM).
            self.user = DesktopUser(
                id=user.id, role=Role(user.role), member_id=user.member_id,
                group_id=user.group_id,
            )
            self.accept()
        finally:
            session.close()