# Phase 1 — Architecture

## Runtime topology
```
+-------------------+        HTTPS / JSON         +----------------------+
| Desktop (PySide6) | <------------------------> | FastAPI server       |
| SQLite (offline)  |        sync queue           | PostgreSQL (source)  |
+-------------------+                             |  + M-Pesa Daraja     |
                                                |  + SMS provider      |
+-------------------+        HTTPS / JSON         |  + Member portal     |
| Member Web Portal | <------------------------> |    (Jinja2 pages)    |
+-------------------+                             +----------------------+
```

- **Server** is the source of truth for money. PostgreSQL via SQLAlchemy.
- **Desktop** works offline against local SQLite; syncs through `/sync`.
- **Member portal** served by FastAPI (responsive pages) for phones.
- M-Pesa callbacks require a hosted HTTPS endpoint.

## Layering (strict)
```
interface  (PySide6 screens / FastAPI routes / Jinja templates)
   |
services   (ALL money + business logic; role checks; atomic txns)
   |
repositories (data access, parameterized/ORM only)
   |
models     (SQLAlchemy ORM entities)
```
Money logic lives ONLY in services. Interface never touches repositories directly.

## Repository layout
```
ChamaManager/
  docs/specs/            this spec set
  server/
    app/
      models/            SQLAlchemy entities
      repositories/      data access
      services/          money + business logic
      api/               FastAPI routers
      portal/            member web pages
      integrations/      mpesa, sms (interface + sandbox impls)
      core/              config, security, db session
    alembic/             migrations
    tests/               pytest
    requirements.txt
  desktop/               PySide6 app (phase 5)
  pyproject.toml
```

## Technology (from requirements)
Desktop Python 3.11+/PySide6/SQLite; Server FastAPI/PostgreSQL;
Data SQLAlchemy/Alembic; Docs ReportLab/openpyxl; Security Argon2/HTTPS;
Testing pytest/PyInstaller.

## Key cross-cutting concerns
- Config via env vars (.env example); secrets never in code/logs.
- Decimal = integer cents end to end.
- All money mutations run inside a single DB transaction with ledger writes.
- Audit log written in the same transaction as the change it records.