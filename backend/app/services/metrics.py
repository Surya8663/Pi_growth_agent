
from decimal import Decimal, ROUND_HALF_UP


def safe_divide(
    numerator: Decimal,
    denominator: Decimal
) -> Decimal | None:
    """Perform division while handling zero denominators."""

    if denominator == 0:
        return None

    return numerator / denominator


def round_value(value: Decimal | None) -> Decimal | None:
    """Round a decimal value to two decimal places."""

    if value is None:
        return None

    return value.quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP
    )


def calculate_ctr(
    clicks: int,
    impressions: int
) -> Decimal | None:
    """Calculate click-through rate as a percentage."""

    result = safe_divide(
        Decimal(clicks) * Decimal("100"),
        Decimal(impressions)
    )

    return round_value(result)


def calculate_cpc(
    ad_spend: Decimal,
    clicks: int
) -> Decimal | None:
    """Calculate cost per click."""

    result = safe_divide(
        ad_spend,
        Decimal(clicks)
    )

    return round_value(result)


def calculate_cpl(
    ad_spend: Decimal,
    leads: int
) -> Decimal | None:
    """Calculate cost per lead."""

    result = safe_divide(
        ad_spend,
        Decimal(leads)
    )

    return round_value(result)


def calculate_cpa(
    ad_spend: Decimal,
    paid_orders: int
) -> Decimal | None:
    """Calculate cost per paid order."""

    result = safe_divide(
        ad_spend,
        Decimal(paid_orders)
    )

    return round_value(result)


def calculate_roas(
    attributed_revenue: Decimal,
    ad_spend: Decimal
) -> Decimal | None:
    """Calculate return on advertising spend."""

    result = safe_divide(
        attributed_revenue,
        ad_spend
    )

    return round_value(result)
