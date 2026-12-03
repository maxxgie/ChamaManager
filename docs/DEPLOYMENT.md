# Deployment Guide

## Server (source of truth)

1. Provision a host with Python 3.11+ and PostgreSQL.
2. Create a database and a least-privilege user.
3. Configure environment (copy `.env.example` to `.env`):
   - `DATABASE_URL=postgresql+psycopg://user:pass@host/chama`
   - `SECRET_KEY` = long random string
   - M-Pesa: start with `MPESA_ENV=sandbox`; switch to `live` only after Safaricom approval.
4. Run migrations:
   ```
   alembic upgrade head
   ```
5. Serve behind HTTPS (nginx/caddy reverse proxy):
   ```
   uvicorn server.main:app --host 0.0.0.0 --port 8000
   ```
6. Create the first admin user (script or seed), then log in.

## Desktop app

```
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[desktop]"
.\.venv\Scripts\python.exe -m desktop.main
```
First run creates a local SQLite DB and a default `admin/admin` user — change it.
Data lives in `desktop/data/chama_desktop.db`.

### Build installers
```
pyinstaller desktop.spec      # -> dist/ChamaManager(.exe)
```

## Member portal
Served by FastAPI at `/` (responsive pages). Members sign in to view their
statement, apply for loans, and pay by M-Pesa STK Push.

## M-Pesa go-live checklist
- Paybill/Till + Safaricom production credentials in env.
- Public HTTPS callback URL registered.
- Two-person approval enabled for B2C.
- Daily reconciliation run.

## Maintenance
- Check backups weekly; test restore monthly.
- Update dependencies monthly; run the test suite before release.
- Keep `SECRET_KEY` and M-Pesa secrets out of source control.