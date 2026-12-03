"""Unit tests for pure money calculations (hand-calculation checks)."""
import pytest

from server.services.money import (
    allocate_repayment_cents,
    arrears_cents,
    available_cash_cents,
    dividend_share_cents,
    exit_settlement_cents,
    flat_interest_cents,
    reducing_month_interest_cents,
    round_half_up,
)


def test_round_half_up():
    assert round_half_up(2.5) == 3
    assert round_half_up(2.4) == 2
    assert round_half_up(-2.5) == -3


def test_flat_interest():
    # 10,000 KES at 2%/month for 6 months = 10000*0.02*6 = 1200 KES
    assert flat_interest_cents(1_000_000, 200, 6) == 120_000


def test_flat_interest_rounding():
    # 1000 cents at 1.5% (150 bp) for 1 month = 15 cents
    assert flat_interest_cents(1000, 150, 1) == 15


def test_reducing_month_interest():
    # 5000 cents outstanding at 2% = 100 cents
    assert reducing_month_interest_cents(5000, 200) == 100


def test_arrears():
    assert arrears_cents(5000, 3000) == 2000
    assert arrears_cents(3000, 5000) == 0  # never negative


def test_available_cash():
    assert available_cash_cents(10_000, 4_000) == 6_000


def test_dividend_share():
    # profit 120000, member 30000 of total 100000 -> 36000
    assert dividend_share_cents(120_000, 30_000, 100_000) == 36_000
    assert dividend_share_cents(120_000, 30_000, 0) == 0


def test_exit_settlement():
    # savings 50000 + div 5000 - loan 20000 - fines 2000 = 33000
    assert exit_settlement_cents(50_000, 5_000, 20_000, 2_000) == 33_000


def test_allocate_repayment_order():
    # penalties first, then interest, then principal
    alloc = allocate_repayment_cents(5000, penalty_cents=1000, interest_cents=2000,
                                     principal_cents=10000)
    assert alloc["penalty"] == 1000
    assert alloc["interest"] == 2000
    assert alloc["principal"] == 2000
    assert alloc["overpayment"] == 0
    assert alloc["principal_balance"] == 8000


def test_allocate_repayment_overpayment():
    alloc = allocate_repayment_cents(20000, penalty_cents=0, interest_cents=0,
                                     principal_cents=5000)
    assert alloc["principal"] == 5000
    assert alloc["overpayment"] == 15000


def test_flat_interest_rejects_negative():
    with pytest.raises(ValueError):
        flat_interest_cents(-1, 200, 6)