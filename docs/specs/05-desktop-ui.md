# Phase 5 — Desktop UI (PySide6)

Left menu → modules. Lists have search + filters. Money actions show a
confirmation summary before posting. Errors say what to fix.

## Screens
login, dashboard, members, member profile, contributions, loans, approvals,
fines, meetings, welfare, expenses, payouts, dividends, M-Pesa reconciliation,
reports, users, settings, audit log, backup, member portal.

## Patterns
- One screen per module; a shared `MoneyDialog` shows debit/credit summary and
  requires confirm before posting.
- Offline store: local SQLite; writes go through the same service layer, then
  queued to `/sync`.
- Theme: light/dark; language EN/SW toggle.
- Global search box in the header.

## Build note
Desktop is phase 5; it reuses server services via a shared core package so
money logic is identical offline and online.