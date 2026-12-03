"""Core desktop screens: dashboard, members, contributions, loans.

All screens extend BaseScreen (uniform DB error handling + rollback) and confirm
before any action. Loans support the full lifecycle: apply, approve, disburse,
repay, reschedule, write-off, and schedule view.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFormLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)
from sqlalchemy import select

from desktop.ui.common import (
    BaseScreen,
    confirm,
    fill_table,
    info,
    loan_code,
    member_code,
    parse_int,
    parse_required,
    warn,
)
from server.models.members import Member
from server.models.money import Account, Contribution
from server.models.loans import Loan
from server.services.contributions import ContributionService
from server.services.ledger import LedgerService
from server.services.loans import LoanService

CARD_STYLE = (
    "font-size: 17px; font-weight: 700; color: #ffffff;"
    "background: #1f4e79; border: 1px solid #163a5a;"
    "border-radius: 8px; padding: 14px;"
)


class DashboardScreen(BaseScreen):
    title = "Dashboard"
    category = "Overview"

    def _build(self):
        layout = QVBoxLayout(self)
        heading = QLabel("Chama Dashboard")
        heading.setStyleSheet("font-size: 20px; font-weight: 700; color: #1f4e79;")
        layout.addWidget(heading)
        self.cards = {}
        for key, label in [
            ("cash", "Cash on hand"),
            ("savings", "Member savings"),
            ("loans", "Loans out"),
            ("welfare", "Welfare fund"),
            ("members", "Active members"),
        ]:
            card = QLabel(f"{label}: —")
            card.setStyleSheet(CARD_STYLE)
            card.setMinimumHeight(56)
            self.cards[key] = card
            layout.addWidget(card)
        layout.addStretch(1)

    def refresh(self):
        ledger = LedgerService(self.session)
        accounts = {a.code: a.id for a in self.session.scalars(
            select(Account).where(Account.group_id == self.group_id)
        )}
        cash = ledger.fund_balance_cents(self.group_id, "GENERAL")
        self.cards["cash"].setText(f"Cash on hand\nKES {cash/100:,.2f}")
        if "SAVINGS" in accounts:
            sav = -ledger.account_balance_cents(accounts["SAVINGS"])
            self.cards["savings"].setText(f"Member savings\nKES {sav/100:,.2f}")
        if "LOANS" in accounts:
            ln = ledger.account_balance_cents(accounts["LOANS"])
            self.cards["loans"].setText(f"Loans out\nKES {ln/100:,.2f}")
        welfare = -ledger.fund_balance_cents(self.group_id, "WELFARE")
        self.cards["welfare"].setText(f"Welfare fund\nKES {welfare/100:,.2f}")
        count = len(self.session.scalars(
            select(Member).where(Member.group_id == self.group_id,
                                 Member.status == "ACTIVE")).all())
        self.cards["members"].setText(f"Active members\n{count}")


class MembersScreen(BaseScreen):
    title = "Members"
    category = "Members"

    def _build(self):
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.nid = QLineEdit()
        self.name = QLineEdit()
        self.phone = QLineEdit()
        form.addRow("National ID", self.nid)
        form.addRow("Name", self.name)
        form.addRow("Phone", self.phone)
        layout.addLayout(form)
        self.add_btn = QPushButton("Add member")
        self.add_btn.clicked.connect(self._add)
        layout.addWidget(self.add_btn)

        actions = QHBoxLayout()
        self.edit_btn = QPushButton("Edit selected")
        self.edit_btn.clicked.connect(self._edit)
        self.deactivate_btn = QPushButton("Deactivate (exit settlement)")
        self.deactivate_btn.clicked.connect(self._deactivate)
        actions.addWidget(self.edit_btn)
        actions.addWidget(self.deactivate_btn)
        layout.addLayout(actions)

        self.table = QTableWidget(0, 5)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        layout.addWidget(self.table)

    def _selected_member(self):
        row = self.table.currentRow()
        if row < 0:
            warn(self, "No selection", "Select a member first")
            return None
        item = self.table.item(row, 0)
        return self.session.get(Member, item.data(Qt.ItemDataRole.UserRole))

    def _add(self):
        if not self.guard("members.manage"):
            return
        try:
            nid = parse_required(self.nid.text(), "National ID")
            name = parse_required(self.name.text(), "Name")
            phone = parse_required(self.phone.text(), "Phone")
        except ValueError as e:
            warn(self, "Invalid input", str(e)); return
        if not confirm(self, "Add member",
                       f"Add member?\n\n{nid} - {name}\nPhone: {phone}"):
            return

        def action():
            dup = self.session.scalar(select(Member).where(
                Member.group_id == self.group_id, Member.national_id == nid))
            if dup:
                raise ValueError("National ID already exists")
            m = Member(group_id=self.group_id, national_id=nid, name=name, phone=phone)
            self.session.add(m)
            self.session.flush()
            return m

        m = self.transact(action)
        if m is not None:
            self.nid.clear(); self.name.clear(); self.phone.clear()
            info(self, "Member added", f"{member_code(m.id)} - {m.name}")
            self.safe_refresh()

    def _edit(self):
        if not self.guard("members.manage"):
            return
        m = self._selected_member()
        if m is None:
            return
        name, ok1 = QInputDialog.getText(self, "Edit name", "Name:", text=m.name)
        phone, ok2 = QInputDialog.getText(self, "Edit phone", "Phone:", text=m.phone)
        if not (ok1 and ok2):
            return
        if not confirm(self, "Save changes", f"Update {member_code(m.id)}?"):
            return

        def action():
            m.name = name.strip()
            m.phone = phone.strip()

        if self.transact(action) is not None:
            info(self, "Updated", member_code(m.id))
            self.safe_refresh()

    def _deactivate(self):
        if not self.guard("members.manage"):
            return
        m = self._selected_member()
        if m is None:
            return
        # Exit settlement preview = savings + dividends - loans - fines (simplified:
        # show savings and outstanding loan principal from the ledger).
        ledger = LedgerService(self.session)
        savings = -ledger.account_balance_cents(
            self.session.scalar(select(Account.id).where(
                Account.group_id == self.group_id, Account.code == "SAVINGS")))
        loan_out = self.session.scalar(
            select(Loan).where(Loan.member_id == m.id, Loan.status != "PAID"))
        loan_balance = loan_out.principal_cents if loan_out else 0
        settlement = savings - loan_balance
        detail = (
            f"Member: {member_code(m.id)} {m.name}\n"
            f"Savings (KES): {savings/100:,.2f}\n"
            f"Loan balance (KES): {loan_balance/100:,.2f}\n"
            f"Estimated settlement (KES): {settlement/100:,.2f}"
        )
        if not confirm(self, "Deactivate member", "Deactivate this member?", detail):
            return

        def action():
            m.status = "INACTIVE"

        if self.transact(action) is not None:
            info(self, "Deactivated", member_code(m.id))
            self.safe_refresh()

    def refresh(self):
        rows = self.session.scalars(select(Member).where(Member.group_id == self.group_id))
        self.table.setRowCount(0)
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(
            ["Code", "National ID", "Name", "Phone", "Status"])
        for m in rows:
            r = self.table.rowCount()
            self.table.insertRow(r)
            code = QTableWidgetItem(member_code(m.id))
            code.setData(Qt.ItemDataRole.UserRole, m.id)
            self.table.setItem(r, 0, code)
            self.table.setItem(r, 1, QTableWidgetItem(m.national_id))
            self.table.setItem(r, 2, QTableWidgetItem(m.name))
            self.table.setItem(r, 3, QTableWidgetItem(m.phone))
            self.table.setItem(r, 4, QTableWidgetItem(m.status))


class ContributionsScreen(BaseScreen):
    title = "Contributions"
    category = "Money"

    def _build(self):
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.member_id = QLineEdit()
        self.amount = QLineEdit()
        self.period = QLineEdit("2026-01")
        self.method = QLineEdit("CASH")
        form.addRow("Member ID", self.member_id)
        form.addRow("Amount (cents)", self.amount)
        form.addRow("Period", self.period)
        form.addRow("Method (CASH/BANK/MPESA)", self.method)
        layout.addLayout(form)
        self.btn = QPushButton("Record contribution")
        self.btn.clicked.connect(self._record)
        layout.addWidget(self.btn)
        self.table = QTableWidget(0, 5)
        layout.addWidget(self.table)

    def _record(self):
        if not self.guard("contributions.record"):
            return
        try:
            member_id = parse_int(self.member_id.text(), "Member ID")
            amount = parse_int(self.amount.text(), "Amount")
            period = parse_required(self.period.text(), "Period")
            method = parse_required(self.method.text(), "Method").upper()
        except ValueError as e:
            warn(self, "Invalid input", str(e)); return
        if not confirm(
            self, "Confirm posting",
            f"Post contribution?\n\nMember: {member_code(member_id)}\n"
            f"Amount: KES {amount/100:,.2f}\nMethod: {method}\nPeriod: {period}",
        ):
            return

        def action():
            return ContributionService(self.session).record(
                self.group_id, member_id, amount, period, method,
                created_by=self.user.id)

        res = self.transact(action)
        if res is not None:
            self.member_id.clear(); self.amount.clear()
            info(self, "Posted", f"Receipt {res.receipt_no}")
            self.safe_refresh()

    def refresh(self):
        rows = self.session.scalars(
            select(Contribution).order_by(Contribution.id.desc()))
        data = [[c.id, member_code(c.member_id), f"{c.amount_cents/100:,.2f}",
                 c.method, c.receipt_no] for c in rows]
        fill_table(self.table, ["ID", "Member", "Amount (KES)", "Method", "Receipt"], data)


class LoansScreen(BaseScreen):
    title = "Loans"
    category = "Money"

    def _build(self):
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.member_id = QLineEdit()
        self.principal = QLineEdit()
        self.rate = QLineEdit("200")
        self.method = QLineEdit("FLAT")
        self.term = QLineEdit("6")
        form.addRow("Member ID", self.member_id)
        form.addRow("Principal (cents)", self.principal)
        form.addRow("Rate (bp/mo)", self.rate)
        form.addRow("Method (FLAT/REDUCING)", self.method)
        form.addRow("Term (months)", self.term)
        layout.addLayout(form)
        self.btn = QPushButton("Apply for loan")
        self.btn.clicked.connect(self._apply)
        layout.addWidget(self.btn)

        actions = QHBoxLayout()
        for label, handler in [
            ("Approve", self._approve),
            ("Disburse", self._disburse),
            ("Repay", self._repay),
            ("Schedule", self._schedule),
            ("Reschedule", self._reschedule),
            ("Write-off", self._writeoff),
        ]:
            b = QPushButton(label)
            b.clicked.connect(handler)
            actions.addWidget(b)
        layout.addLayout(actions)

        self.table = QTableWidget(0, 5)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        layout.addWidget(self.table)

    def _selected_loan(self):
        row = self.table.currentRow()
        if row < 0:
            warn(self, "No selection", "Select a loan first")
            return None
        item = self.table.item(row, 0)
        return self.session.get(Loan, item.data(Qt.ItemDataRole.UserRole))

    def _apply(self):
        if not self.guard("loans.apply"):
            return
        try:
            member_id = parse_int(self.member_id.text(), "Member ID")
            principal = parse_int(self.principal.text(), "Principal")
            rate = parse_int(self.rate.text(), "Rate")
            term = parse_int(self.term.text(), "Term")
            method = parse_required(self.method.text(), "Method").upper()
        except ValueError as e:
            warn(self, "Invalid input", str(e)); return
        if not confirm(
            self, "Confirm application",
            f"Apply for loan?\n\nMember: {member_code(member_id)}\n"
            f"Principal: KES {principal/100:,.2f}\nMethod: {method}\n"
            f"Rate: {rate} bp/mo, Term: {term} months",
        ):
            return

        def action():
            return LoanService(self.session).apply(
                self.group_id, member_id, principal, rate, method, term)

        loan = self.transact(action)
        if loan is not None:
            self.member_id.clear(); self.principal.clear()
            info(self, "Applied", f"{loan_code(loan.id)} pending approval")
            self.safe_refresh()

    def _approve(self):
        if not self.guard("loans.approve"):
            return
        loan = self._selected_loan()
        if loan is None:
            return
        applicant_member_id, ok = QInputDialog.getInt(
            self, "Applicant", "Applicant member ID (for self-approval check):", 0)
        if not ok:
            return
        if not confirm(self, "Approve loan",
                       f"Approve {loan_code(loan.id)}?\nPrincipal: KES "
                       f"{loan.principal_cents/100:,.2f}"):
            return

        def action():
            LoanService(self.session).approve(
                loan, approver_user_id=self.user.id,
                applicant_member_id=applicant_member_id or None)

        if self.transact(action) is not None:
            info(self, "Approved", loan_code(loan.id))
            self.safe_refresh()

    def _disburse(self):
        if not self.guard("loans.manage"):
            return
        loan = self._selected_loan()
        if loan is None:
            return
        cash = LedgerService(self.session).fund_balance_cents(self.group_id, "GENERAL")
        if not confirm(
            self, "Disburse loan",
            f"Disburse {loan_code(loan.id)}?\n\n"
            f"Principal: KES {loan.principal_cents/100:,.2f}\n"
            f"Available cash: KES {cash/100:,.2f}",
        ):
            return

        def action():
            LoanService(self.session).disburse(
                loan, created_by=self.user.id, available_cash_cents=cash)

        if self.transact(action) is not None:
            info(self, "Disbursed", loan_code(loan.id))
            self.safe_refresh()

    def _repay(self):
        loan = self._selected_loan()
        if loan is None:
            return
        amount, ok = QInputDialog.getInt(
            self, "Repayment", "Repayment amount (cents):", 0)
        if not ok:
            return
        cash = LedgerService(self.session).fund_balance_cents(self.group_id, "GENERAL")
        if not confirm(
            self, "Record repayment",
            f"Record repayment on {loan_code(loan.id)}?\n\n"
            f"Amount: KES {amount/100:,.2f}",
        ):
            return

        def action():
            return LoanService(self.session).repay(
                loan, amount, created_by=self.user.id, available_cash_cents=cash)

        alloc = self.transact(action)
        if alloc is not None:
            info(self, "Repaid",
                 f"Penalty {alloc['penalty']/100:,.2f}, "
                 f"Interest {alloc['interest']/100:,.2f}, "
                 f"Principal {alloc['principal']/100:,.2f}")
            self.safe_refresh()

    def _schedule(self):
        loan = self._selected_loan()
        if loan is None:
            return
        rows = sorted(loan.schedules, key=lambda s: s.due_no)
        data = [[s.due_no, s.due_date.isoformat(),
                 f"{s.principal_due_cents/100:,.2f}",
                 f"{s.interest_due_cents/100:,.2f}",
                 f"{s.paid_cents/100:,.2f}"] for s in rows]
        from PySide6.QtWidgets import QDialog, QDialogButtonBox

        dlg = QDialog(self)
        dlg.setWindowTitle(f"Schedule - {loan_code(loan.id)}")
        lay = QVBoxLayout(dlg)
        t = QTableWidget(len(rows), 5)
        t.setHorizontalHeaderLabels(
            ["#", "Due", "Principal", "Interest", "Paid"])
        for r, row in enumerate(data):
            for c, val in enumerate(row):
                t.setItem(r, c, QTableWidgetItem(str(val)))
        lay.addWidget(t)
        dlg.addWidget(QDialogButtonBox(QDialogButtonBox.Ok))
        dlg.exec()

    def _reschedule(self):
        if not self.guard("loans.manage"):
            return
        loan = self._selected_loan()
        if loan is None:
            return
        from datetime import date as date_cls

        text, ok = QInputDialog.getText(
            self, "Reschedule", "New first due date (YYYY-MM-DD):",
            text=date_cls.today().isoformat())
        if not ok:
            return
        try:
            new_due = date_cls.fromisoformat(text.strip())
        except ValueError:
            warn(self, "Invalid date", "Use YYYY-MM-DD"); return
        if not confirm(self, "Reschedule", f"Move {loan_code(loan.id)} to start {new_due}?"):
            return

        def action():
            LoanService(self.session).reschedule(loan, new_due)

        if self.transact(action) is not None:
            info(self, "Rescheduled", loan_code(loan.id))
            self.safe_refresh()

    def _writeoff(self):
        if not self.guard("loans.manage"):
            return
        loan = self._selected_loan()
        if loan is None:
            return
        reason, ok = QInputDialog.getText(self, "Write-off", "Reason:")
        if not ok or not reason.strip():
            return
        if not confirm(self, "Write off loan",
                       f"Write off {loan_code(loan.id)}?\n\nReason: {reason.strip()}\n"
                       f"This posts a reversal; it cannot be undone."):
            return

        def action():
            LoanService(self.session).write_off(loan, reason.strip(), self.user.id)

        if self.transact(action) is not None:
            info(self, "Written off", loan_code(loan.id))
            self.safe_refresh()

    def refresh(self):
        rows = self.session.scalars(select(Loan).where(Loan.group_id == self.group_id))
        self.table.setRowCount(0)
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(
            ["Loan", "Member", "Principal (KES)", "Method", "Status"])
        for ln in rows:
            r = self.table.rowCount()
            self.table.insertRow(r)
            code = QTableWidgetItem(loan_code(ln.id))
            code.setData(Qt.ItemDataRole.UserRole, ln.id)
            self.table.setItem(r, 0, code)
            self.table.setItem(r, 1, QTableWidgetItem(member_code(ln.member_id)))
            self.table.setItem(r, 2, QTableWidgetItem(f"{ln.principal_cents/100:,.2f}"))
            self.table.setItem(r, 3, QTableWidgetItem(ln.method))
            self.table.setItem(r, 4, QTableWidgetItem(ln.status))