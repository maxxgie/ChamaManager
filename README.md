# Chama Manager

A controlled, traceable management system for Kenyan savings groups (chamas):
savings, contributions, loans, fines, meetings, welfare, merry-go-rounds,
dividends, M-Pesa and reports.

See [`docs/specs/`](docs/specs/) for the phased build specification derived from
the requirements document.

## Layout

```
server/        FastAPI + SQLAlchemy + PostgreSQL/SQLite (source of truth)
  models/      ORM entities
  services/    ALL money/business logic (integer cents, double-entry)
  api/         REST routers
  core/        config, db, security, auth
  alembic/     migrations
  tests/       pytest (money, roles, services, API)
desktop/       PySide6 desktop app (phase 5)
docs/specs/    phased specifications
```

## Quick start (server)

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
Copy-Item .env.example .env   # then edit secrets
.\.venv\Scripts\python.exe -m uvicorn server.main:app --reload
# open http://127.0.0.1:8000/docs
```

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

## Money rules (enforced in services)

- Integer cents (KES), never floating point.
- Double-entry ledger; every posting balances (Σdebit == Σcredit).
- Financial records are never deleted; corrections are reversals.
- Repayment allocation: penalties → interest → principal.
- No self-approval of loans or payouts; payout ≤ available cash.
- Role checks in services and API, not only the UI.

## Status

Phases 1–4 built: architecture, data model, core services (contributions,
loans, dividends, ledger) with tests, and the FastAPI API with auth.
Remaining per spec: M-Pesa/SMS integrations (phase 6), desktop UI (phase 5),
reports/packaging (phase 7).