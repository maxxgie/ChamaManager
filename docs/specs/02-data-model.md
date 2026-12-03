# Phase 2 — Data Model

All amounts stored as **integer cents (KES)**; never floating point.
Financial rows are never hard-deleted; corrections are reversing entries.

## Entity groups

### Identity & access
- `groups` (id, name, branch, constitution_doc, created_at)
- `group_settings` (group_id, financial_year_start, contribution_amount_cents,
  frequency, loan_limit_cents, monthly_rate_bp, fine rules, approval rules)
- `users` (id, group_id, member_id?, username, password_hash, role, is_active,
  failed_attempts, locked_until)
- `roles` enum: ADMIN, TREASURER, SECRETARY, AUDITOR, MEMBER
- `sessions` (id, user_id, token_hash, expires_at, device)
- `audit_log` (id, group_id, user_id, action, record, old_value, new_value, time)

### Members
- `members` (id, group_id, national_id, name, phone, join_date, status,
  photo, next_of_kin_id?)
- `next_of_kin` (id, member_id, name, phone, relationship)
- `documents` (id, member_id, kind, path)
- `beneficiaries` (id, member_id, name, phone, share_bp)

### Money (double-entry)
- `accounts` (id, group_id, code, name, kind[ASSET|LIABILITY|EQUITY|INCOME|EXPENSE], fund)
- `ledger_entries` (id, txn_id, account_id, debit_cents, credit_cents,
  created_by, created_at)  -- sum(debit)=sum(credit) per txn_id
- `contributions` (id, member_id, amount_cents, period, method[CASH|BANK|MPESA],
  reference, receipt_no, posted_txn_id)
- `receipts` (id, number, member_id, amount_cents, method, reference)
- `expenses` (id, group_id, category, amount_cents, receipt_path, txn_id)

### Loans
- `loans` (id, group_id, member_id, product, principal_cents,
  rate_bp, method[FLAT|REDUCING], term_months, status, approved_by,
  disbursed_txn_id)
- `guarantors` (id, loan_id, member_id, guaranteed_cents, consent)
- `schedules` (id, loan_id, due_no, due_date, principal_due_cents,
  interest_due_cents, paid_cents)
- `repayments` (id, loan_id, amount_cents, allocation_json, txn_id)
- `penalties` (id, loan_id, kind, amount_cents, status)

### Activities
- `meetings` (id, group_id, date, agenda, minutes, link)
- `attendance` (id, meeting_id, member_id, present)
- `fines` (id, group_id, member_id, reason, amount_cents, status, waiver_reason)
- `welfare_claims` (id, group_id, member_id, amount_cents, status, txn_id)
- `rotations` (id, group_id, member_id, round_no, amount_cents, paid)
- `dividends` (id, group_id, year, total_cents, formula, posted_txn_id)

### Integration
- `mpesa_transactions` (id, receipt_no, checkout_id, phone, amount_cents,
  type[STK|C2B|B2C], status, posted)
- `sms_messages` (id, phone, body, provider_ref, status)
- `sync_queue` (id, device_id, payload, status, conflicts)

## Relationships
- One member → many contributions, loans, fines.
- One loan → many schedule rows and guarantors.
- One transaction (`txn_id`) → ≥2 balancing ledger entries.

## Invariants (enforced in services + DB checks)
1. Per `txn_id`: SUM(debit_cents) == SUM(credit_cents).
2. Available cash per fund = received − paid out; payout ≤ available.
3. No self-approval of loan/payout (approved_by != applicant).
4. Rule changes never mutate existing loans.
5. Each M-Pesa receipt posts exactly once (unique receipt_no).
6. Repayment allocation order: penalties → interest → principal.