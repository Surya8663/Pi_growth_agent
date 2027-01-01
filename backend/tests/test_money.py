
from decimal import Decimal

import pytest

from backend.app.services.money import (
    rupees_to_paise,
    paise_to_rupees
)


def test_rupees_to_paise():

    assert rupees_to_paise(
        Decimal("1499.99")
    ) == 149999


def test_paise_to_rupees():

    assert paise_to_rupees(
        149999
    ) == Decimal("1499.99")


def test_zero_amount():

    assert rupees_to_paise(
        Decimal("0")
    ) == 0

    assert paise_to_rupees(
        0
    ) == Decimal("0.00")


def test_negative_rupees():

    with pytest.raises(ValueError):
        rupees_to_paise(Decimal("-100"))


def test_negative_paise():

    with pytest.raises(ValueError):
        paise_to_rupees(-100)


def test_fractional_paise():

    with pytest.raises(ValueError):
        rupees_to_paise(Decimal("99.999"))


def test_invalid_rupee_type():

    with pytest.raises(TypeError):
        rupees_to_paise(99.99)


def test_invalid_paise_type():

    with pytest.raises(TypeError):
        paise_to_rupees(99.99)


def test_non_finite_amount():

    with pytest.raises(ValueError):
        rupees_to_paise(Decimal("Infinity"))


def test_currency_round_trip():

    original = Decimal("1234.56")

    stored = rupees_to_paise(original)

    restored = paise_to_rupees(stored)

    assert original == restored
