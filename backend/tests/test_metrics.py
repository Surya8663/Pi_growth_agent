
from decimal import Decimal

from backend.app.services.metrics import (
    calculate_ctr,
    calculate_cpc,
    calculate_cpl,
    calculate_cpa,
    calculate_roas
)


def test_ctr():
    result = calculate_ctr(1000, 25000)
    assert result == Decimal("4.00")


def test_cpc():
    result = calculate_cpc(Decimal("2000"), 1000)
    assert result == Decimal("2.00")


def test_cpl():
    result = calculate_cpl(Decimal("2000"), 100)
    assert result == Decimal("20.00")


def test_cpa():
    result = calculate_cpa(Decimal("2000"), 20)
    assert result == Decimal("100.00")


def test_roas():
    result = calculate_roas(
        Decimal("10000"),
        Decimal("2000")
    )
    assert result == Decimal("5.00")


def test_ctr_zero_impressions():
    assert calculate_ctr(10, 0) is None


def test_cpc_zero_clicks():
    assert calculate_cpc(Decimal("500"), 0) is None


def test_cpl_zero_leads():
    assert calculate_cpl(Decimal("500"), 0) is None


def test_cpa_zero_orders():
    assert calculate_cpa(Decimal("500"), 0) is None


def test_roas_zero_spend():
    assert calculate_roas(
        Decimal("1000"),
        Decimal("0")
    ) is None


def test_rounding():
    result = calculate_cpc(Decimal("10"), 3)
    assert result == Decimal("3.33")


def test_zero_revenue():
    result = calculate_roas(
        Decimal("0"),
        Decimal("500")
    )
    assert result == Decimal("0.00")
