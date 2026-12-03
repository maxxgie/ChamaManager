"""Pure money calculations in integer cents.

These functions contain no I/O so they can be unit tested against hand
calculations. All inputs/outputs are integer cents; rates are basis points
(1 bp = 0.01%). Rounding is round-half-up to the nearest cent.
"""
from __future__ import annotations


def round_half_up(value: float) -> int:
    """Round a float to nearest int, halves away from zero, as integer cents."""
    if value >= 0:
        return int(value + 0.5)
    return -int(-value + 0.5)


def flat_interest_cents(principal_cents: int, monthly_rate_bp: int, months: int) -> int:
    """Flat interest = principal x monthly rate x months."""
    if principal_cents < 0 or months < 0:
        raise ValueError("principal and months must be non-negative")
    raw = principal_cents * monthly_rate_bp * months / 10000.0
    return round_half_up(raw)


def reducing_month_interest_cents(outstanding_cents: int, monthly_rate_bp: int) -> int:
    """One month's interest on the outstanding principal (reducing balance)."""
    if outstanding_cents < 0:
        raise ValueError("outstanding must be non-negative")
    raw = outstanding_cents * monthly_rate_bp / 10000.0
    return round_half_up(raw)


def arrears_cents(due_cents: int, paid_cents: int) -> int:
    """Arrears = contributions due - contributions paid (never negative)."""
    return max(0, due_cents - paid_cents)


def available_cash_cents(received_cents: int, paid_out_cents: int) -> int:
    """Available cash per fund = money received - money paid out."""
    return received_cents - paid_out_cents


def dividend_share_cents(profit_cents: int, member_savings_cents: int,
                         total_savings_cents: int) -> int:
    """Dividend share = distributable profit x member savings / total savings."""
    if total_savings_cents <= 0:
        return 0
    raw = profit_cents * member_savings_cents / total_savings_cents
    return round_half_up(raw)


def exit_settlement_cents(savings_cents: int, dividends_due_cents: int,
                          loan_balance_cents: int, unpaid_fines_cents: int) -> int:
    """Exit settlement = savings + dividends due - loan balance - unpaid fines."""
    return savings_cents + dividends_due_cents - loan_balance_cents - unpaid_fines_cents


def allocate_repayment_cents(amount_cents: int, penalty_cents: int,
                             interest_cents: int, principal_cents: int) -> dict[str, int]:
    """Apply a repayment to penalties first, then interest, then principal.

    Returns the split and the remaining balances after allocation.
    """
    if amount_cents < 0:
        raise ValueError("amount must be non-negative")
    remaining = amount_cents

    to_penalty = min(remaining, penalty_cents)
    remaining -= to_penalty

    to_interest = min(remaining, interest_cents)
    remaining -= to_interest

    to_principal = min(remaining, principal_cents)
    remaining -= to_principal

    return {
        "penalty": to_penalty,
        "interest": to_interest,
        "principal": to_principal,
        "overpayment": remaining,
        "penalty_balance": penalty_cents - to_penalty,
        "interest_balance": interest_cents - to_interest,
        "principal_balance": principal_cents - to_principal,
    }