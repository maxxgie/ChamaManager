"""Activity desktop screens: fines, meetings, welfare, expenses, payouts, dividends.

Every action confirms first and runs through BaseScreen (rollback + friendly
errors). Rows carry their record id for row-based actions.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QInputDialog,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)
from sqlalchemy import select

from desktop.ui.common import (
    BaseScreen,
    claim_code,
    confirm,
    expense_code,
    fill_table,
    fine_code,
    info,
    member_code,
    parse_int,
    parse_required,
    rotation_code,
    warn,
)
from server.models.activities import Fine, Meeting, Rotation, WelfareClaim
from server.models.money import Expense
from server.services.activities import (
    ExpenseService,
    FineService,
    MeetingService,
    PayoutService,
    WelfareService,
)
from server.services.dividends import DividendService
from server.services.ledger import LedgerService


def _cash(session, group_id: int) -> int:
    return LedgerService(session).fund_balance_cents(group_id, "GENERAL")


def _selected_id(table, row_getter) -> int | None:
    row = table.currentRow()
    if row < 0:
        return None
    item = table.item(row, 0)
    return item.data(Qt.ItemDataRole.UserRole) if item else None


class FinesScreen(BaseScreen):
    title = "Fines"
    category = "Activities"

    def _build(self):
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.member_id = QLineEdit()
        self.reason = QLineEdit()
        self.amount = QLineEdit()
        form.addRow("Member ID", self.member_id)
        form.addRow("Reason", self.reason)
        form.addRow("Amount (cents)", self.amount)
        layout.addLayout(form)
        self.btn = QPushButton("Add fine")
        self.btn.clicked.connect(self._add)
        layout.addWidget(self.btn)

        actions = QHBoxLayout()
        self.pay_btn = QPushButton("Pay selected")
        self.pay_btn.clicked.connect(self._pay)
        self.waive_btn = QPushButton("Waive selected")
        self.waive_btn.clicked.connect(self._waive)
        actions.addWidget(self.pay_btn)
        actions.addWidget(self.waive_btn)
        layout.addLayout(actions)

        self.table = QTableWidget(0, 5)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        layout.addWidget(self.table)

    def _add(self):
        if not self.guard("members.manage"):
            return
        try:
            member_id = parse_int(self.member_id.text(), "Member ID")
            reason = parse_required(self.reason.text(), "Reason")
            amount = parse_int(self.amount.text(), "Amount")
        except ValueError as e:
            warn(self, "Invalid input", str(e)); return
        if not confirm(self, "Add fine",
                       f"Fine {member_code(member_id)}?\n\nReason: {reason}\n"
                       f"Amount: KES {amount/100:,.2f}"):
            return

        def action():
            return FineService(self.session).create(self.group_id, member_id, reason, amount)

        f = self.transact(action)
        if f is not None:
            self.member_id.clear(); self.reason.clear(); self.amount.clear()
            info(self, "Fine added", fine_code(f.id))
            self.safe_refresh()

    def _pay(self):
        if not self.guard("contributions.record"):
            return
        fid = _selected_id(self.table, None)
        if fid is None:
            warn(self, "No selection", "Select a fine first"); return
        f = self.session.get(Fine, fid)
        if not confirm(self, "Pay fine",
                       f"Record payment for {fine_code(fid)}?\n\n"
                       f"Amount: KES {f.amount_cents/100:,.2f}"):
            return

        def action():
            return FineService(self.session).pay(fid, created_by=self.user.id)

        if self.transact(action) is not None:
            info(self, "Paid", fine_code(fid))
            self.safe_refresh()

    def _waive(self):
        if not self.guard("members.manage"):
            return
        fid = _selected_id(self.table, None)
        if fid is None:
            warn(self, "No selection", "Select a fine first"); return
        reason, ok = QInputDialog.getText(self, "Waive fine", "Reason:")
        if not ok or not reason.strip():
            return
        if not confirm(self, "Waive fine",
                       f"Waive {fine_code(fid)}?\n\nReason: {reason.strip()}"):
            return

        def action():
            FineService(self.session).waive(fid, reason.strip())

        if self.transact(action) is not None:
            info(self, "Waived", fine_code(fid))
            self.safe_refresh()

    def refresh(self):
        rows = self.session.scalars(select(Fine).where(Fine.group_id == self.group_id))
        self.table.setRowCount(0)
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(
            ["Fine", "Member", "Reason", "Amount (KES)", "Status"])
        for f in rows:
            r = self.table.rowCount()
            self.table.insertRow(r)
            code = QTableWidgetItem(fine_code(f.id))
            code.setData(Qt.ItemDataRole.UserRole, f.id)
            self.table.setItem(r, 0, code)
            self.table.setItem(r, 1, QTableWidgetItem(member_code(f.member_id)))
            self.table.setItem(r, 2, QTableWidgetItem(f.reason))
            self.table.setItem(r, 3, QTableWidgetItem(f"{f.amount_cents/100:,.2f}"))
            self.table.setItem(r, 4, QTableWidgetItem(f.status))


class MeetingsScreen(BaseScreen):
    title = "Meetings"
    category = "Activities"

    def _build(self):
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.date = QLineEdit()
        self.agenda = QLineEdit()
        form.addRow("Date (YYYY-MM-DD)", self.date)
        form.addRow("Agenda", self.agenda)
        layout.addLayout(form)
        self.btn = QPushButton("Schedule meeting")
        self.btn.clicked.connect(self._add)
        layout.addWidget(self.btn)

        actions = QHBoxLayout()
        self.att_btn = QPushButton("Mark attendance")
        self.att_btn.clicked.connect(self._attendance)
        self.min_btn = QPushButton("Set minutes")
        self.min_btn.clicked.connect(self._minutes)
        actions.addWidget(self.att_btn)
        actions.addWidget(self.min_btn)
        layout.addLayout(actions)

        self.table = QTableWidget(0, 3)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        layout.addWidget(self.table)

    def _add(self):
        if not self.guard("meetings.manage"):
            return
        from datetime import date as date_cls

        try:
            d = date_cls.fromisoformat(parse_required(self.date.text(), "Date"))
        except ValueError:
            warn(self, "Invalid date", "Use YYYY-MM-DD"); return
        if not confirm(self, "Schedule meeting",
                       f"Schedule meeting on {d}?\n\nAgenda: {self.agenda.text()}"):
            return

        def action():
            return MeetingService(self.session).create(self.group_id, d, self.agenda.text())

        mt = self.transact(action)
        if mt is not None:
            self.date.clear(); self.agenda.clear()
            info(self, "Scheduled", f"Meeting #{mt.id}")
            self.safe_refresh()

    def _attendance(self):
        if not self.guard("attendance.manage"):
            return
        mid = _selected_id(self.table, None)
        if mid is None:
            warn(self, "No selection", "Select a meeting first"); return
        member_id, ok1 = QInputDialog.getInt(self, "Attendance", "Member ID:", 0)
        if not ok1:
            return
        present = QInputDialog.getItem(
            self, "Attendance", "Present?", ["Yes", "No"], 0)[1] == "Yes"
        if not confirm(self, "Mark attendance",
                       f"Meeting #{mid}, member {member_code(member_id)}: "
                       f"{'present' if present else 'absent'}?"):
            return

        def action():
            MeetingService(self.session).mark_attendance(mid, member_id, present)

        if self.transact(action) is not None:
            info(self, "Recorded", "Attendance saved")
            self.safe_refresh()

    def _minutes(self):
        if not self.guard("meetings.manage"):
            return
        mid = _selected_id(self.table, None)
        if mid is None:
            warn(self, "No selection", "Select a meeting first"); return
        text, ok = QInputDialog.getMultiLineText(self, "Minutes", "Minutes:")
        if not ok:
            return
        if not confirm(self, "Save minutes", f"Save minutes for meeting #{mid}?"):
            return

        def action():
            MeetingService(self.session).set_minutes(mid, text)

        if self.transact(action) is not None:
            info(self, "Saved", "Minutes updated")
            self.safe_refresh()

    def refresh(self):
        rows = self.session.scalars(select(Meeting).where(Meeting.group_id == self.group_id))
        self.table.setRowCount(0)
        self.table.setColumnCount(3)
        self.table.setHorizontalHeaderLabels(["ID", "Date", "Agenda"])
        for mt in rows:
            r = self.table.rowCount()
            self.table.insertRow(r)
            code = QTableWidgetItem(str(mt.id))
            code.setData(Qt.ItemDataRole.UserRole, mt.id)
            self.table.setItem(r, 0, code)
            self.table.setItem(r, 1, QTableWidgetItem(mt.date.isoformat()))
            self.table.setItem(r, 2, QTableWidgetItem(mt.agenda or ""))


class WelfareScreen(BaseScreen):
    title = "Welfare"
    category = "Activities"

    def _build(self):
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.member_id = QLineEdit()
        self.amount = QLineEdit()
        form.addRow("Member ID", self.member_id)
        form.addRow("Amount (cents)", self.amount)
        layout.addLayout(form)
        self.btn = QPushButton("Submit claim")
        self.btn.clicked.connect(self._add)
        layout.addWidget(self.btn)
        self.pay_btn = QPushButton("Pay selected claim")
        self.pay_btn.clicked.connect(self._pay)
        layout.addWidget(self.pay_btn)
        self.table = QTableWidget(0, 4)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        layout.addWidget(self.table)

    def _add(self):
        if not self.guard("members.manage"):
            return
        try:
            member_id = parse_int(self.member_id.text(), "Member ID")
            amount = parse_int(self.amount.text(), "Amount")
        except ValueError as e:
            warn(self, "Invalid input", str(e)); return
        if not confirm(self, "Submit claim",
                       f"Welfare claim for {member_code(member_id)}?\n\n"
                       f"Amount: KES {amount/100:,.2f}"):
            return

        def action():
            return WelfareService(self.session).claim(self.group_id, member_id, amount)

        c = self.transact(action)
        if c is not None:
            self.member_id.clear(); self.amount.clear()
            info(self, "Claim submitted", claim_code(c.id))
            self.safe_refresh()

    def _pay(self):
        if not self.guard("payouts.manage"):
            return
        cid = _selected_id(self.table, None)
        if cid is None:
            warn(self, "No selection", "Select a claim first"); return
        c = self.session.get(WelfareClaim, cid)
        cash = _cash(self.session, self.group_id)
        if not confirm(self, "Pay claim",
                       f"Pay {claim_code(cid)}?\n\n"
                       f"Amount: KES {c.amount_cents/100:,.2f}\n"
                       f"Welfare cash: KES {cash/100:,.2f}"):
            return

        def action():
            return WelfareService(self.session).pay(
                cid, created_by=self.user.id, available_cash_cents=cash)

        if self.transact(action) is not None:
            info(self, "Paid", claim_code(cid))
            self.safe_refresh()

    def refresh(self):
        rows = self.session.scalars(
            select(WelfareClaim).where(WelfareClaim.group_id == self.group_id))
        self.table.setRowCount(0)
        self.table.setColumnCount(4)
        self.table.setHorizontalHeaderLabels(
            ["Claim", "Member", "Amount (KES)", "Status"])
        for c in rows:
            r = self.table.rowCount()
            self.table.insertRow(r)
            code = QTableWidgetItem(claim_code(c.id))
            code.setData(Qt.ItemDataRole.UserRole, c.id)
            self.table.setItem(r, 0, code)
            self.table.setItem(r, 1, QTableWidgetItem(member_code(c.member_id)))
            self.table.setItem(r, 2, QTableWidgetItem(f"{c.amount_cents/100:,.2f}"))
            self.table.setItem(r, 3, QTableWidgetItem(c.status))


class ExpensesScreen(BaseScreen):
    title = "Expenses"
    category = "Money"

    def _build(self):
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.category = QLineEdit()
        self.amount = QLineEdit()
        form.addRow("Category", self.category)
        form.addRow("Amount (cents)", self.amount)
        layout.addLayout(form)
        self.btn = QPushButton("Record expense")
        self.btn.clicked.connect(self._add)
        layout.addWidget(self.btn)
        self.table = QTableWidget(0, 3)
        layout.addWidget(self.table)

    def _add(self):
        if not self.guard("expenses.manage"):
            return
        try:
            category = parse_required(self.category.text(), "Category")
            amount = parse_int(self.amount.text(), "Amount")
        except ValueError as e:
            warn(self, "Invalid input", str(e)); return
        if not confirm(self, "Confirm expense",
                       f"Record expense?\n\nCategory: {category}\n"
                       f"Amount: KES {amount/100:,.2f}"):
            return

        def action():
            return ExpenseService(self.session).record(
                self.group_id, category, amount, created_by=self.user.id,
                available_cash_cents=_cash(self.session, self.group_id))

        e = self.transact(action)
        if e is not None:
            self.category.clear(); self.amount.clear()
            info(self, "Recorded", expense_code(e.id))
            self.safe_refresh()

    def refresh(self):
        rows = self.session.scalars(select(Expense).where(Expense.group_id == self.group_id))
        data = [[expense_code(e.id), e.category, f"{e.amount_cents/100:,.2f}"] for e in rows]
        fill_table(self.table, ["Expense", "Category", "Amount (KES)"], data)


class PayoutsScreen(BaseScreen):
    title = "Merry-Go-Round"
    category = "Activities"

    def _build(self):
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.member_id = QLineEdit()
        self.round_no = QLineEdit("1")
        self.amount = QLineEdit()
        form.addRow("Member ID", self.member_id)
        form.addRow("Round", self.round_no)
        form.addRow("Amount (cents)", self.amount)
        layout.addLayout(form)
        self.btn = QPushButton("Schedule payout")
        self.btn.clicked.connect(self._add)
        layout.addWidget(self.btn)
        self.pay_btn = QPushButton("Pay selected")
        self.pay_btn.clicked.connect(self._pay)
        layout.addWidget(self.pay_btn)
        self.table = QTableWidget(0, 5)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        layout.addWidget(self.table)

    def _add(self):
        if not self.guard("payouts.manage"):
            return
        try:
            member_id = parse_int(self.member_id.text(), "Member ID")
            round_no = parse_int(self.round_no.text(), "Round")
            amount = parse_int(self.amount.text(), "Amount")
        except ValueError as e:
            warn(self, "Invalid input", str(e)); return
        if not confirm(self, "Schedule payout",
                       f"Schedule round {round_no} for {member_code(member_id)}?\n\n"
                       f"Amount: KES {amount/100:,.2f}"):
            return

        def action():
            return PayoutService(self.session).schedule(
                self.group_id, member_id, round_no, amount)

        r = self.transact(action)
        if r is not None:
            self.member_id.clear(); self.amount.clear()
            info(self, "Scheduled", rotation_code(r.id))
            self.safe_refresh()

    def _pay(self):
        if not self.guard("payouts.manage"):
            return
        rid = _selected_id(self.table, None)
        if rid is None:
            warn(self, "No selection", "Select a rotation first"); return
        r = self.session.get(Rotation, rid)
        cash = _cash(self.session, self.group_id)
        if not confirm(self, "Pay rotation",
                       f"Pay {rotation_code(rid)}?\n\n"
                       f"Amount: KES {r.amount_cents/100:,.2f}\n"
                       f"Available cash: KES {cash/100:,.2f}"):
            return

        def action():
            return PayoutService(self.session).pay(
                rid, created_by=self.user.id, available_cash_cents=cash)

        if self.transact(action) is not None:
            info(self, "Paid", rotation_code(rid))
            self.safe_refresh()

    def refresh(self):
        rows = self.session.scalars(select(Rotation).where(Rotation.group_id == self.group_id))
        self.table.setRowCount(0)
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(
            ["Rotation", "Member", "Round", "Amount (KES)", "Status"])
        for r in rows:
            row = self.table.rowCount()
            self.table.insertRow(row)
            code = QTableWidgetItem(rotation_code(r.id))
            code.setData(Qt.ItemDataRole.UserRole, r.id)
            self.table.setItem(row, 0, code)
            self.table.setItem(row, 1, QTableWidgetItem(member_code(r.member_id)))
            self.table.setItem(row, 2, QTableWidgetItem(str(r.round_no)))
            self.table.setItem(row, 3, QTableWidgetItem(f"{r.amount_cents/100:,.2f}"))
            self.table.setItem(row, 4, QTableWidgetItem("paid" if r.paid else "pending"))


class DividendsScreen(BaseScreen):
    title = "Dividends"
    category = "Money"

    def _build(self):
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.year = QLineEdit("2026")
        self.profit = QLineEdit()
        form.addRow("Year", self.year)
        form.addRow("Distributable profit (cents)", self.profit)
        layout.addLayout(form)
        self.preview_btn = QPushButton("Preview")
        self.preview_btn.clicked.connect(self._preview)
        self.post_btn = QPushButton("Post dividends")
        self.post_btn.clicked.connect(self._post)
        layout.addWidget(self.preview_btn)
        layout.addWidget(self.post_btn)
        self.table = QTableWidget(0, 3)
        layout.addWidget(self.table)
        self._preview_data = None

    def _read_inputs(self):
        year = parse_int(self.year.text(), "Year")
        profit = parse_int(self.profit.text(), "Profit")
        return year, profit

    def _preview(self):
        if not self.guard("reports.view"):
            return
        try:
            year, profit = self._read_inputs()
        except ValueError as e:
            warn(self, "Invalid input", str(e)); return

        def action():
            return DividendService(self.session).preview(self.group_id, year, profit)

        preview = self.transact(action)
        if preview is None:
            return
        self._preview_data = preview
        data = [[member_code(ln.member_id), f"{ln.savings_cents/100:,.2f}",
                 f"{ln.share_cents/100:,.2f}"] for ln in preview.lines]
        fill_table(self.table, ["Member", "Savings (KES)", "Share (KES)"], data)

    def _post(self):
        if not self.guard("dividends.post"):
            return
        if self._preview_data is None:
            warn(self, "No preview", "Preview the dividends first"); return
        total = sum(ln.share_cents for ln in self._preview_data.lines)
        if not confirm(self, "Confirm posting",
                       f"Post dividends totalling KES {total/100:,.2f}?\n\n"
                       f"Available cash: KES "
                       f"{_cash(self.session, self.group_id)/100:,.2f}"):
            return

        def action():
            return DividendService(self.session).post(
                self.group_id, self._preview_data, created_by=self.user.id,
                applicant_member_id=None,
                available_cash_cents=_cash(self.session, self.group_id))

        txn = self.transact(action)
        if txn is not None:
            info(self, "Posted", f"Transaction {txn[:8]}")
            self._preview_data = None
            self.table.setRowCount(0)