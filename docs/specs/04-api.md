# Phase 4 — Server API (FastAPI)

Base: `/api`. JSON. Auth via session token (Argon2 password verify).
Every route enforces role in the service layer.

## Auth
- `POST /auth/login` {username,password} -> token (lockout after N fails)
- `POST /auth/logout`
- `POST /auth/change-password`
- `POST /auth/reset` (admin)

## Members
- `GET/POST /members`, `GET/PUT /members/{id}`, `POST /members/{id}/deactivate`
- `GET /members/{id}/statement` (PDF/Excel via ?format=)

## Contributions & payments
- `POST /contributions` (cash/bank/mpesa)
- `POST /payments/stk` -> start STK Push
- `POST /mpesa/callback` -> receive result (idempotent by receipt_no)
- `POST /mpesa/reconcile`

## Loans
- `POST /loans` apply; `POST /loans/{id}/approve`; `POST /loans/{id}/disburse`
- `POST /loans/{id}/repay`; `GET /loans/{id}/schedule`
- `POST /loans/{id}/reschedule`; `POST /loans/{id}/writeoff`

## Activities
- fines, meetings, attendance, welfare, expenses, payouts, dividends
  (preview + post), rotations.

## Reports
- `GET /reports/{name}` (member statement, monthly summary, cashbook,
  trial balance, income & expenditure, loan book, arrears, defaulters,
  fines, attendance, mpesa reconciliation) -> PDF/Excel.

## Admin
- users, settings, audit log (`GET /audit`), backups, groups.

## Sync
- `POST /sync` {device_id, changes[]} -> server-confirmed postings + conflicts.

## Conventions
- Errors: `{error:{code,message,fields?}}` actionable.
- Idempotency keys on money POSTs.
- Rate limiting + callback validation on M-Pesa routes.
- Pagination + filters on all list endpoints.