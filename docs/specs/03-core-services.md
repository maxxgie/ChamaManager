# Phase 3 — Core Services (Money Logic)

All services: integer cents, atomic transaction, role check, audit entry,
double-entry ledger. This is the correctness gate of the whole system.

## Shared primitives
- `LedgerService.post(txn_id, entries[], created_by)` — validates balanced
  (Σdebit==Σcredit), writes rows atomically.
- `BalanceService.available_cash(fund)` — Σreceived − Σpaid per fund.
- `AuditService.record(...)` — same txn as the change.
- `RoleGuard.require(user, action)` — raises on insufficient role.

## Contributions
- `record_contribution(member, amount, method, reference)`:
  - reject duplicate reference; generate numbered receipt;
  - DR cash/bank/mpesa, CR member savings; post ledger; audit.
- Supports full/partial/advance; arrears = due − paid.

## Loans
- `apply(member, principal, product, guarantors)` — eligibility (limit, arrears).
- `approve(loan, approver)` — block self-approval; set approved_by.
- `disburse(loan)` — check available cash; DR loan receivable, CR cash; schedule.
- `generate_schedule(loan)`:
  - Flat: interest = principal × monthly_rate × months.
  - Reducing: monthly interest = outstanding_principal × monthly_rate.
- `repay(loan, amount)` — allocate penalties → interest → principal; update
  schedule; overpayment handling; early repayment; top-ups; reschedule; default.
- `penalties` for late payment; `write_off` with reason (reversal, not delete).

## Dividends
- `preview(year)` — distributable profit × member_savings ÷ total_savings.
- `post(preview, approver)` — block self-approval; DR/Cr; one payout per member;
  payout ≤ available cash.

## Fines, welfare, expenses, payouts, merry-go-round
- Fines with waiver (reason required); welfare claims; expenses with categories;
  merry-go-round rotation payout; all via LedgerService, all ≤ available cash.

## Exit settlement
`savings + dividends_due − loan_balance − unpaid_fines` (clamp negatives per rules).

## Rounding
Single documented rounding rule (round half up to cent) applied at posting,
covered by tests against hand calculations.

## Test hooks
Pure functions for interest/arrears/dividend/settlement so they are unit tested
without a DB where possible; service methods tested with an in-memory session.