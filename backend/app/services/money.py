
from decimal import Decimal


def rupees_to_paise(amount: Decimal) -> int:
    """Convert a non-negative rupee amount to paise."""

    if not isinstance(amount, Decimal):
        raise TypeError("Amount must be a Decimal")

    if not amount.is_finite() or amount < 0:
        raise ValueError(
            "Amount must be finite and non-negative"
        )

    paise = amount * Decimal("100")

    if paise != paise.to_integral_value():
        raise ValueError(
            "Amount cannot contain fractions of a paise"
        )

    return int(paise)


def paise_to_rupees(amount: int) -> Decimal:
    """Convert a non-negative paise amount to rupees."""

    if type(amount) is not int:
        raise TypeError("Amount must be an integer")

    if amount < 0:
        raise ValueError("Amount cannot be negative")

    return (
        Decimal(amount) / Decimal("100")
    ).quantize(Decimal("0.01"))
