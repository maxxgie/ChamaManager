# User Guide

## Roles
- **Admin**: users, settings, rules, backups; approves loans/payouts (not own).
- **Treasurer**: contributions, loans, expenses, reconciliation, reports.
- **Secretary**: members, meetings, attendance, minutes.
- **Auditor**: read-only access to all records and the audit log.
- **Member**: view own statement, apply for loans, pay by M-Pesa.

## Recording a contribution (Treasurer)
1. Open **Contributions**.
2. Enter member ID, amount in cents, period, method (CASH/BANK/MPESA).
3. Review the confirmation summary and confirm.
4. A numbered receipt is issued and the ledger is updated.

## Applying for a loan (Member/Treasurer)
1. Open **Loans**, enter member, principal (cents), rate (bp/month), method
   (FLAT/REDUCING), term.
2. Confirm. The loan is PENDING until an Admin/Treasurer approves it.
3. After approval, disburse (cash must be sufficient).
4. Repayments apply to penalties first, then interest, then principal.

## M-Pesa payments (Member)
1. Choose **Pay by M-Pesa** (STK Push) from the portal.
2. Enter PIN on the phone prompt.
3. The payment posts once; the receipt appears in the statement.

## Meetings and fines (Secretary)
- Create a meeting, mark attendance, add minutes.
- Fines can be paid or waived (waiver requires a reason).

## Dividends (Treasurer/Admin)
1. Open **Dividends**, preview the split (profit x savings / total savings).
2. Confirm to post. No self-approval; payout cannot exceed available cash.

## Reports
Open **Reports** and pick any report (statement, cashbook, trial balance,
income & expenditure, loan book, arrears, defaulters, fines, attendance,
M-Pesa reconciliation). Download as PDF or Excel.

## Offline use (Desktop)
The desktop app records offline and syncs when the server is reachable.
Money postings are confirmed by the server; conflicts are flagged for the
treasurer, never silently merged.

## Getting help
- English/Kiswahili toggle and dark mode are in Settings.
- Global search is in the header.
- Contact your system administrator for access or backup issues.