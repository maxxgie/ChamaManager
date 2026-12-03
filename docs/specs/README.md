# Chama Manager — Build Specification (Phased)

Source: `Chama Manager Requirements.docx` (Dec 3, 2026).
This folder turns that requirements document into an executable, phased build plan.
Each phase is a self-contained spec that the build follows in order.

## Phase index

| Phase | Spec | Delivers |
|-------|------|----------|
| 0 | [00-overview.md](00-overview.md) | Scope, goals, definition of done |
| 1 | [01-architecture.md](01-architecture.md) | Layered architecture, repo layout, runtime topology |
| 2 | [02-data-model.md](02-data-model.md) | Schema, tables, relationships, money invariants |
| 3 | [03-core-services.md](03-core-services.md) | Money logic: ledger, contributions, loans, dividends |
| 4 | [04-api.md](04-api.md) | FastAPI endpoints, auth, M-Pesa callbacks, sync |
| 5 | [05-desktop-ui.md](05-desktop-ui.md) | PySide6 desktop screens |
| 6 | [06-integrations.md](06-integrations.md) | M-Pesa Daraja, SMS, offline sync |
| 7 | [07-testing-delivery.md](07-testing-delivery.md) | Test matrix, packaging, acceptance checklist |

## Build order

1. Phase 1 scaffold + Phase 2 data model (foundation).
2. Phase 3 core money services + tests (the heart; must be correct first).
3. Phase 4 API on top of services.
4. Phase 6 integrations behind interfaces (sandbox first).
5. Phase 5 desktop UI.
6. Phase 7 tests, packaging, docs.

## Guiding rules (from requirements)

- Money in integer cents (KES), never float.
- Double-entry ledger; every money action is one atomic transaction.
- Financial records are never deleted — corrections are reversals with reasons.
- No payout exceeds available cash in its fund; nobody approves their own loan/payout.
- Role checks enforced in services and server, not only in the UI.
- Sandbox M-Pesa first; live switch by configuration only.