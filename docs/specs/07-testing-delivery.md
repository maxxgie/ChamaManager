# Phase 7 — Testing, Delivery & Acceptance

## Test matrix
- Unit: flat/reducing interest, penalties, dividends, arrears, exit settlement,
  available-cash — checked against hand calculations.
- Role permission tests: each role can do only what is permitted.
- M-Pesa: duplicate + failed callback tests (post exactly once).
- Offline sync: no loss, conflicts flagged.
- Backup: restore test.
- Ledger: balances after every scenario.

## Deliverables
Complete source (no placeholders), Alembic migrations, tests, sample data,
`.env.example`, PyInstaller installers (Win+Linux), deployment guide, user guide.

## Acceptance checklist (gate to live)
- [ ] All roles can do only what is permitted
- [ ] Ledger balances after every test scenario
- [ ] Loan schedules match hand calculations
- [ ] M-Pesa sandbox payments post exactly once
- [ ] Reports match ledger totals
- [ ] Backup restores successfully
- [ ] Offline records sync without loss
- [ ] A real treasurer completes main tasks on sample data
- [ ] Security review done before handling real money

## Prototype-week plan (from requirements)
D1 DB/login/roles · D2 members/contributions · D3 loans/calcs ·
D4 fines/meetings/welfare/payouts · D5 reports/dashboard ·
D6 M-Pesa sandbox/SMS/portal/sync · D7 testing/packaging/docs.

## Deployment & maintenance
HTTPS + PostgreSQL server; install desktop; import members + opening balances and
verify totals; train on sample data; run parallel one cycle. Weekly backup check,
monthly dependency update, test every change.