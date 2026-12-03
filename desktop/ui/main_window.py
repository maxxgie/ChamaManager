"""Main window: categorised left-menu navigation to every module.

Tabs are grouped by category with section headers, and the menu keeps a flat
index map so QListWidget rows map 1:1 to stacked screens.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QHBoxLayout,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QStackedWidget,
    QWidget,
)

from desktop.ui.screens import (
    ContributionsScreen,
    DashboardScreen,
    LoansScreen,
    MembersScreen,
)
from desktop.ui.screens_activities import (
    DividendsScreen,
    ExpensesScreen,
    FinesScreen,
    MeetingsScreen,
    PayoutsScreen,
    WelfareScreen,
)
from desktop.ui.screens_admin import (
    AuditScreen,
    BackupScreen,
    ReportsScreen,
    SettingsScreen,
    UsersScreen,
)

# Ordered categories -> screens. The menu renders a header row per category.
CATEGORIES: list[tuple[str, list[type]]] = [
    ("Overview", [DashboardScreen]),
    ("Members", [MembersScreen]),
    ("Money", [ContributionsScreen, LoansScreen, ExpensesScreen, DividendsScreen]),
    ("Activities", [FinesScreen, MeetingsScreen, WelfareScreen, PayoutsScreen]),
    ("Reports", [ReportsScreen]),
    ("Admin", [UsersScreen, SettingsScreen, AuditScreen, BackupScreen]),
]


class MainWindow(QMainWindow):
    def __init__(self, session, user, group_id: int):
        super().__init__()
        self.setWindowTitle("Chama Manager")
        self.resize(1100, 680)

        central = QWidget()
        layout = QHBoxLayout(central)

        self.menu = QListWidget()
        self.menu.setFixedWidth(200)
        self.stack = QStackedWidget()
        self._row_to_index: dict[int, int] = {}

        for category, screens in CATEGORIES:
            header = QListWidgetItem(category.upper())
            header.setFlags(header.flags() & ~Qt.ItemIsSelectable)
            self.menu.addItem(header)
            for screen_cls in screens:
                row = self.menu.count()
                self.menu.addItem(f"   {screen_cls.title}")
                index = self.stack.addWidget(screen_cls(session, user, group_id))
                self._row_to_index[row] = index

        self.menu.currentRowChanged.connect(self._on_row_changed)
        # select the first real screen (skip the first header row)
        first_screen_row = next(iter(self._row_to_index))
        self.menu.setCurrentRow(first_screen_row)

        layout.addWidget(self.menu)
        layout.addWidget(self.stack)
        self.setCentralWidget(central)

    def _on_row_changed(self, row: int):
        index = self._row_to_index.get(row)
        if index is not None:
            self.stack.setCurrentIndex(index)

    def refresh_current(self):
        widget = self.stack.currentWidget()
        if hasattr(widget, "safe_refresh"):
            widget.safe_refresh()