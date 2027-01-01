
from dataclasses import dataclass
from decimal import Decimal

from backend.app.services.metrics import (
    safe_divide,
    round_value,
    calculate_roas
)


@dataclass(frozen=True)
class ProfitabilityResult:
    gross_collected_revenue: Decimal
    net_revenue: Decimal
    cogs: Decimal
    payment_fees: Decimal
    fulfilment_cost: Decimal
    ad_spend: Decimal
    contribution_before_ads: Decimal
    contribution_after_ads: Decimal
    contribution_margin_pct: Decimal | None
    gross_roas: Decimal | None
    net_roas: Decimal | None
    break_even_roas: Decimal | None


def calculate_profitability(
    gross_order_value: Decimal,
    discounts: Decimal,
    refunds: Decimal,
    ad_spend: Decimal,
    cogs_pct: Decimal,
    payment_fee_pct: Decimal,
    fulfilment_cost: Decimal
) -> ProfitabilityResult:
    """Calculate campaign-level estimated profitability."""

    inputs = {
        "gross_order_value": gross_order_value,
        "discounts": discounts,
        "refunds": refunds,
        "ad_spend": ad_spend,
        "cogs_pct": cogs_pct,
        "payment_fee_pct": payment_fee_pct,
        "fulfilment_cost": fulfilment_cost
    }

    # Validate financial inputs
    for name, value in inputs.items():
        if not isinstance(value, Decimal):
            raise TypeError(
                f"{name} must be a Decimal"
            )

        if not value.is_finite() or value < 0:
            raise ValueError(
                f"{name} must be finite and non-negative"
            )

    if cogs_pct > 100 or payment_fee_pct > 100:
        raise ValueError(
            "Percentage values cannot exceed 100"
        )

    if discounts > gross_order_value:
        raise ValueError(
            "Discounts cannot exceed gross order value"
        )

    gross_collected = gross_order_value - discounts

    if refunds > gross_collected:
        raise ValueError(
            "Refunds cannot exceed collected revenue"
        )

    # Revenue calculations
    net_revenue = gross_collected - refunds

    # Estimated variable costs
    cogs = round_value(
        net_revenue * cogs_pct / Decimal("100")
    )

    payment_fees = round_value(
        gross_collected
        * payment_fee_pct
        / Decimal("100")
    )

    # Contribution calculations
    contribution_before_ads = (
        net_revenue
        - cogs
        - payment_fees
        - fulfilment_cost
    )

    contribution_after_ads = (
        contribution_before_ads - ad_spend
    )

    contribution_margin = safe_divide(
        contribution_after_ads * Decimal("100"),
        net_revenue
    )

    # Advertising efficiency
    gross_roas = calculate_roas(
        gross_collected,
        ad_spend
    )

    net_roas = calculate_roas(
        net_revenue,
        ad_spend
    )

    # Break-even net ROAS
    break_even_roas = None

    if contribution_before_ads > 0:
        break_even_roas = safe_divide(
            net_revenue,
            contribution_before_ads
        )

    return ProfitabilityResult(
        gross_collected_revenue=round_value(
            gross_collected
        ),
        net_revenue=round_value(net_revenue),
        cogs=cogs,
        payment_fees=payment_fees,
        fulfilment_cost=round_value(fulfilment_cost),
        ad_spend=round_value(ad_spend),
        contribution_before_ads=round_value(
            contribution_before_ads
        ),
        contribution_after_ads=round_value(
            contribution_after_ads
        ),
        contribution_margin_pct=round_value(
            contribution_margin
        ),
        gross_roas=gross_roas,
        net_roas=net_roas,
        break_even_roas=round_value(break_even_roas)
    )
