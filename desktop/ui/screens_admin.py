"""Admin desktop screens: reports, audit log, users, settings, backup."""
from __future__ import annotations

import shutil
from pathlib import Path

from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFormLayout,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QVBoxLayout,
)
from sqlalchemy import select

from desktop.db import DB_PATH
from desktop.ui.common import (
    BaseScreen,
    confirm,
    fill_table,
    info,
    parse_required,
    warn,
)
from server.core.security import Role, hash_password
from server.models.identity import AuditLog, GroupSettings, User
from server.reports import REPORT_NAMES, build_report, render_excel, render_pdf


class ReportsScreen(BaseScreen):
    title = "Reports"
    category = "Reports"

    def _build(self):
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.report = QComboBox()
        self.report.addItems(REPORT_NAMES)
        self.fmt = QComboBox()
        self.fmt.addItems(["pdf", "excel"])
        form.addRow("Report", self.report)
        form.addRow("Format", self.fmt)
        layout.addLayout(form)
        self.preview_btn = QPushButton("Preview")
        self.preview_btn.clicked.connect(self._preview)
        self.save_btn = QPushButton("Save to file...")
        self.save_btn.clicked.connect(self._save)
        layout.addWidget(self.preview_btn)
        layout.addWidget(self.save_btn)
        self.table = QTableWidget(0, 1)
        layout.addWidget(self.table)
        self._report = None

    def _build_report(self):
        name = self.report.currentText()
        member_id = None
        if name == "member_statement":
            from PySide6.QtWidgets import QInputDialog

            mid, ok = QInputDialog.getInt(self, "Member", "Member ID:")
            if not ok:
                return None
            member_id = mid
        return build_report(self.session, self.group_id, name, member_id)

    def _preview(self):
        if not self.guard("reports.view"):
            return
        try:
            self._report = self._build_report()
        except Exception as e:  # noqa: BLE001
            warn(self, "Failed", str(e)); return
        if self._report is None:
            return
        data = [[str(c) for c in row] for row in self._report.rows]
        fill_table(self.table, self._report.headers, data)

    def _save(self):
        if self._report is None:
            warn(self, "No report", "Preview a report first")
            return
        if self.fmt.currentText() == "excel":
            content = render_excel(self._report)
            filt = "Excel (*.xlsx)"
        else:
            content = render_pdf(self._report)
            filt = "PDF (*.pdf)"
        path, _ = QFileDialog.getSaveFileName(self, "Save report", "", filt)
        if not path:
            return
        try:
            Path(path).write_bytes(content)
        except OSError as e:
            warn(self, "Save failed", str(e)); return
        info(self, "Saved", path)


class AuditScreen(BaseScreen):
    title = "Audit Log"
    category = "Admin"

    def _build(self):
        layout = QVBoxLayout(self)
        self.table = QTableWidget(0, 6)
        layout.addWidget(self.table)

    def refresh(self):
        rows = self.session.scalars(
            select(AuditLog).where(AuditLog.group_id == self.group_id)
            .order_by(AuditLog.id.desc()))
        data = [[a.id, a.user_id, a.action, a.record,
                 (a.old_value or "")[:40], a.time.strftime("%Y-%m-%d %H:%M")] for a in rows]
        fill_table(self.table, ["ID", "User", "Action", "Record", "Old", "Time"], data)


class UsersScreen(BaseScreen):
    title = "Users"
    category = "Admin"

    def _build(self):
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.username = QLineEdit()
        self.password = QLineEdit()
        self.role = QComboBox()
        self.role.addItems([r.value for r in Role])
        form.addRow("Username", self.username)
        form.addRow("Password", self.password)
        form.addRow("Role", self.role)
        layout.addLayout(form)
        self.btn = QPushButton("Create user")
        self.btn.clicked.connect(self._add)
        layout.addWidget(self.btn)
        self.table = QTableWidget(0, 3)
        layout.addWidget(self.table)

    def _add(self):
        if not self.guard("users.manage"):
            return
        try:
            username = parse_required(self.username.text(), "Username")
            password = parse_required(self.password.text(), "Password")
        except ValueError as e:
            warn(self, "Invalid input", str(e)); return

        def action():
            dup = self.session.scalar(select(User).where(User.username == username))
            if dup:
                raise ValueError("Username already exists")
            u = User(group_id=self.group_id, username=username,
                     password_hash=hash_password(password),
                     role=Role(self.role.currentText()))
            self.session.add(u)
            self.session.flush()
            return u

        if not confirm(self, "Create user",
                       f"Create user?\n\nUsername: {username}\n"
                       f"Role: {self.role.currentText()}"):
            return
        u = self.transact(action)
        if u is not None:
            self.username.clear(); self.password.clear()
            info(self, "User created", username)
            self.safe_refresh()

    def refresh(self):
        rows = self.session.scalars(select(User).where(User.group_id == self.group_id))
        data = [[u.id, u.username, u.role, "active" if u.is_active else "disabled"] for u in rows]
        fill_table(self.table, ["ID", "Username", "Role", "Status"], data)


class SettingsScreen(BaseScreen):
    title = "Settings"
    category = "Admin"

    def _build(self):
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.contribution = QLineEdit()
        self.loan_limit = QLineEdit()
        self.rate = QLineEdit()
        form.addRow("Contribution (cents)", self.contribution)
        form.addRow("Loan limit (cents)", self.loan_limit)
        form.addRow("Monthly rate (bp)", self.rate)
        layout.addLayout(form)
        self.btn = QPushButton("Save settings")
        self.btn.clicked.connect(self._save)
        layout.addWidget(self.btn)
        layout.addStretch(1)

    def refresh(self):
        s = self.session.get(GroupSettings, self._settings_id())
        if s:
            self.contribution.setText(str(s.contribution_amount_cents))
            self.loan_limit.setText(str(s.loan_limit_cents))
            self.rate.setText(str(s.monthly_rate_bp))

    def _settings_id(self) -> int:
        s = self.session.scalar(
            select(GroupSettings).where(GroupSettings.group_id == self.group_id))
        return s.id if s else 0

    def _save(self):
        if not self.guard("settings.manage"):
            return
        from desktop.ui.common import parse_int

        try:
            contribution = parse_int(self.contribution.text(), "Contribution")
            loan_limit = parse_int(self.loan_limit.text(), "Loan limit")
            rate = parse_int(self.rate.text(), "Rate")
        except ValueError as e:
            warn(self, "Invalid input", str(e)); return

        def action():
            s = self.session.scalar(
                select(GroupSettings).where(GroupSettings.group_id == self.group_id))
            if not s:
                s = GroupSettings(group_id=self.group_id)
                self.session.add(s)
            s.contribution_amount_cents = contribution
            s.loan_limit_cents = loan_limit
            s.monthly_rate_bp = rate

        if not confirm(self, "Save settings",
                       f"Update group rules?\n\nContribution: {contribution}\n"
                       f"Loan limit: {loan_limit}\nMonthly rate: {rate} bp"):
            return
        if self.transact(action) is not None:
            info(self, "Saved", "Group settings updated")


class BackupScreen(BaseScreen):
    title = "Backup"
    category = "Admin"

    def _build(self):
        layout = QVBoxLayout(self)
        self.path_label = QLineEdit(str(DB_PATH))
        self.path_label.setReadOnly(True)
        layout.addWidget(self.path_label)
        self.btn = QPushButton("Back up database...")
        self.btn.clicked.connect(self._backup)
        layout.addWidget(self.btn)
        layout.addStretch(1)

    def refresh(self):
        self.path_label.setText(str(DB_PATH))

    def _backup(self):
        if not self.guard("backups.manage"):
            return
        if not DB_PATH.exists():
            warn(self, "No database", "No local database file found")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Save backup", "chama_backup.db",
                                              "SQLite (*.db)")
        if not path:
            return
        if not confirm(self, "Back up database",
                       f"Write a consistent backup to:\n{path}"):
            return
        try:
            # Checkpoint WAL into the main file before copying for a consistent backup.
            self.session.commit()
            shutil.copy2(DB_PATH, path)
        except OSError as e:
            warn(self, "Backup failed", str(e)); return
        info(self, "Backup complete", path)