"""Shared desktop UI helpers: unique IDs, DB error handling, table utilities.

Centralises:
- unique human-readable identifiers (codes) and strong references,
- a BaseScreen that wraps every DB action with rollback + friendly errors,
- capability guards and confirmation dialogs,
- table filling and input parsing.
"""
from __future__ import annotations

import uuid
from typing import Callable, Iterable

from PySide6.QtWidgets import (
    QMessageBox,
    QTableWidget,
    QTableWidgetItem,
    QWidget,
)
from sqlalchemy.exc import SQLAlchemyError

from server.core.security import Actor, PermissionError_, Role, RoleGuard


# --------------------------------------------------------------------------- #
# Unique identifiers
# --------------------------------------------------------------------------- #
def new_uid(prefix: str = "ID") -> str:
    """A strong, unique reference (UUID4, short, prefixed)."""
    return f"{prefix}-{uuid.uuid4().hex[:12].upper()}"


def member_code(member_id: int) -> str:
    return f"MEM-{member_id:05d}"


def loan_code(loan_id: int) -> str:
    return f"LN-{loan_id:05d}"


def fine_code(fine_id: int) -> str:
    return f"FINE-{fine_id:05d}"


def claim_code(claim_id: int) -> str:
    return f"WEL-{claim_id:05d}"


def expense_code(expense_id: int) -> str:
    return f"EXP-{expense_id:05d}"


def rotation_code(rotation_id: int) -> str:
    return f"MGR-{rotation_id:05d}"


# --------------------------------------------------------------------------- #
# Dialogs
# --------------------------------------------------------------------------- #
def info(parent: QWidget, title: str, text: str) -> None:
    QMessageBox.information(parent, title, text)


def warn(parent: QWidget, title: str, text: str) -> None:
    QMessageBox.warning(parent, title, text)


def confirm(parent: QWidget, title: str, text: str, detailed: str = "") -> bool:
    box = QMessageBox(parent)
    box.setWindowTitle(title)
    box.setText(text)
    if detailed:
        box.setDetailedText(detailed)
    box.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
    box.setDefaultButton(QMessageBox.No)
    return box.exec() == QMessageBox.Yes


# --------------------------------------------------------------------------- #
# Input parsing
# --------------------------------------------------------------------------- #
def parse_int(text: str, field: str) -> int:
    text = (text or "").strip()
    if not text:
        raise ValueError(f"{field} is required")
    try:
        return int(text)
    except ValueError:
        raise ValueError(f"{field} must be a whole number")


def parse_required(text: str, field: str) -> str:
    text = (text or "").strip()
    if not text:
        raise ValueError(f"{field} is required")
    return text


# --------------------------------------------------------------------------- #
# Table helpers
# --------------------------------------------------------------------------- #
def fill_table(table: QTableWidget, headers: list[str], rows: Iterable[list]) -> None:
    table.clear()
    table.setColumnCount(len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.setRowCount(0)
    for row in rows:
        r = table.rowCount()
        table.insertRow(r)
        for c, value in enumerate(row):
            table.setItem(r, c, QTableWidgetItem("" if value is None else str(value)))
    table.resizeColumnsToContents()


# --------------------------------------------------------------------------- #
# Base screen with uniform DB error handling
# --------------------------------------------------------------------------- #
class BaseScreen(QWidget):
    title = "Screen"
    category = "General"

    def __init__(self, session, user, group_id: int, parent=None):
        super().__init__(parent)
        self.session = session
        self.user = user
        self.group_id = group_id
        self.actor = Actor(id=user.id, role=Role(user.role), member_id=user.member_id)
        self._build()
        self.safe_refresh()

    # overridable -----------------------------------------------------------
    def _build(self):  # pragma: no cover
        raise NotImplementedError

    def refresh(self):  # pragma: no cover
        pass

    # helpers ---------------------------------------------------------------
    def guard(self, capability: str) -> bool:
        """Return True if allowed; otherwise warn and return False."""
        if RoleGuard.has(self.actor.role, capability):
            return True
        warn(self, "Not allowed",
             f"Role {self.actor.role.value} cannot perform {capability}.")
        return False

    def safe_refresh(self) -> None:
        """Run refresh() with DB error handling; never crash the UI."""
        try:
            self.refresh()
        except SQLAlchemyError as e:
            self.session.rollback()
            warn(self, "Database error", f"Could not load data:\n{e}")
        except Exception as e:  # noqa: BLE001 - defensive UI boundary
            warn(self, "Unexpected error", f"Could not load data:\n{e}")

    def transact(self, action: Callable[[], object], success: str = "Saved") -> object | None:
        """Run a DB action with rollback + friendly error handling.

        Returns the action result, or None on failure.
        """
        try:
            result = action()
            self.session.commit()
            return result
        except PermissionError_ as e:
            self.session.rollback()
            warn(self, "Not allowed", str(e))
        except (ValueError, SQLAlchemyError) as e:
            self.session.rollback()
            warn(self, "Failed", str(e))
        except Exception as e:  # noqa: BLE001 - defensive UI boundary
            self.session.rollback()
            warn(self, "Unexpected error", str(e))
        return None

    def refresh_and_keep(self) -> None:
        self.safe_refresh()