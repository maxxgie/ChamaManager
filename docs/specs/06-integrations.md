# Phase 6 — Integrations (M-Pesa, SMS, Sync)

Build against Daraja **sandbox** first; live switch by configuration only.

## M-Pesa (Daraja)
| Feature | Requirement |
|---|---|
| STK Push | member pays contributions/loans/fines from phone prompt |
| C2B | Paybill/Till received and matched to members |
| B2C | loan/payout disbursement, approved by a second person |
| Status checks | pending/timeout verified before any retry |
| Unmatched | held in queue for treasurer to assign |
| Duplicates | each receipt posts only once |
| Reconciliation | daily M-Pesa vs system comparison |

Interface `MpesaProvider` with `SandboxMpesa` and `LiveMpesa` impls.
Callbacks validated, idempotent by `receipt_no`, rate limited.

## SMS
Configurable provider; receipts + reminders. Interface `SmsProvider`.

## Sync
Offline-first. Server confirms money postings; conflicts flagged, never
silently merged. `sync_queue` + `conflicts` surfaced to treasurer.

## Constraint
M-Pesa actions/callbacks need internet + hosted HTTPS. Live needs Paybill/Till
and Safaricom approval. Until then: sandbox + manual entry.