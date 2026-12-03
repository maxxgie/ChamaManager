# Phase 0 — Overview & Definition of Done

## Purpose
Replace manual chama record keeping with one controlled, traceable system for
savings, lending, welfare funds and merry-go-rounds. Not for regulated
deposit-taking or public lending.

## In scope (single release)
Login/settings, members, contributions, loans, fines/meetings, welfare/expenses/
payouts, dividends, dashboard/notifications, plus: multiple groups, online
registration, savings goals, loan products, investments, full accounting,
payments, online meetings, communication, Android app + member portal, 2FA,
analytics, i18n (EN/SW), dark mode, scheduled reports, subscription billing.

## Out of scope
Regulated deposit-taking, public lending, Safaricom approval itself.

## Stakeholders
Member, chairperson, treasurer, secretary, auditor, admin, developer, Safaricom.

## Objectives (acceptance drivers)
1. Record every shilling with a receipt and an audit trail.
2. Show each member's position at any time.
3. Reduce calculation errors and missed repayments.
4. Produce meeting reports in minutes.

## Non-functional targets
- NFR1 Performance: common screens < 2s at 500 members.
- NFR2 Reliability: no half-posted transactions after a crash.
- NFR3 Security: role check on every action.
- NFR4 Usability: new treasurer records a payment after brief training.
- NFR5 Portability: Windows and Linux.
- NFR6 Maintainability: layered code, tests on money logic.
- NFR7 Recoverability: daily backup, tested restore.

## Definition of done
See [07-testing-delivery.md](07-testing-delivery.md) acceptance checklist.
Core money correctness (ledger balances, schedules match hand calcs, dividends,
arrears) is the gate; UI/integrations layer on top.