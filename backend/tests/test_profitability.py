
from decimal import Decimal

import pytest

from backend.app.services.profitability import (
    calculate_profitability
)


def sample_inputs(**overrides):
    """Create reusable test inputs."""

    inputs = {
        "gross_order_value": Decimal("35000"),
        "discounts": Decimal("5000"),
        "refunds": Decimal("6000"),
        "ad_spend": Decimal("10000"),
        "cogs_pct": Decimal("50"),
        "payment_fee_pct": Decimal("2"),
        "fulfilment_cost": Decimal("0")
    }

    inputs.update(overrides)

    return inputs


def test_prd_profitability_example():
    result = calculate_profitability(
        **sample_inputs()
    )

    assert result.gross_collected_revenue == Decimal("30000")
    assert result.net_revenue == Decimal("24000")
    assert result.cogs == Decimal("12000")
    assert result.payment_fees == Decimal("600")
    assert result.contribution_before_ads == Decimal("11400")
    assert result.contribution_after_ads == Decimal("1400")
    assert result.contribution_margin_pct == Decimal("5.83")
    assert result.gross_roas == Decimal("3.00")
    assert result.net_roas == Decimal("2.40")
    assert result.break_even_roas == Decimal("2.11")


def test_unprofitable_campaign():
    result = calculate_profitability(
        **sample_inputs(
            cogs_pct=Decimal("90")
        )
    )

    assert result.contribution_after_ads < 0


def test_zero_ad_spend():
    result = calculate_profitability(
        **sample_inputs(
            ad_spend=Decimal("0")
        )
    )

    assert result.gross_roas is None
    assert result.net_roas is None


def test_full_refund():
    result = calculate_profitability(
        **sample_inputs(
            refunds=Decimal("30000")
        )
    )

    assert result.net_revenue == Decimal("0")
    assert result.contribution_margin_pct is None
    assert result.payment_fees == Decimal("600")


def test_no_positive_break_even_roas():
    result = calculate_profitability(
        **sample_inputs(
            cogs_pct=Decimal("100")
        )
    )

    assert result.break_even_roas is None


def test_fulfilment_cost():
    result = calculate_profitability(
        **sample_inputs(
            fulfilment_cost=Decimal("500")
        )
    )

    assert result.contribution_after_ads == Decimal("900")


def test_negative_refund():
    with pytest.raises(ValueError):
        calculate_profitability(
            **sample_inputs(
                refunds=Decimal("-100")
            )
        )


def test_excessive_refund():
    with pytest.raises(ValueError):
        calculate_profitability(
            **sample_inputs(
                refunds=Decimal("40000")
            )
        )


def test_excessive_discount():
    with pytest.raises(ValueError):
        calculate_profitability(
            **sample_inputs(
                discounts=Decimal("40000")
            )
        )


def test_invalid_percentage():
    with pytest.raises(ValueError):
        calculate_profitability(
            **sample_inputs(
                cogs_pct=Decimal("150")
            )
        )


def test_invalid_input_type():
    with pytest.raises(TypeError):
        calculate_profitability(
            **sample_inputs(
                ad_spend=1000.0
            )
        )


def test_non_finite_input():
    with pytest.raises(ValueError):
        calculate_profitability(
            **sample_inputs(
                ad_spend=Decimal("NaN")
            )
        )
