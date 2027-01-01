
import pytest

from backend.app.services.trusted_evidence import (
    TrustedPaymentLink,
    build_synthetic_registry,
    verify_payment_link
)


@pytest.fixture
def registry():

    return build_synthetic_registry()


def test_registry_size(registry):

    assert len(registry) == 52


def test_valid_payment_link(registry):

    assert verify_payment_link(
        registry,
        "SYNTHETIC-C001-001",
        "M001",
        "C001",
        "TXN-C001-001"
    ) is True


def test_unknown_payment_link(registry):

    assert verify_payment_link(
        registry,
        "UNKNOWN-LINK",
        "M001",
        "C001",
        "TXN-C001-001"
    ) is False


def test_wrong_merchant(registry):

    assert verify_payment_link(
        registry,
        "SYNTHETIC-C001-001",
        "M002",
        "C001",
        "TXN-C001-001"
    ) is False


def test_wrong_campaign(registry):

    assert verify_payment_link(
        registry,
        "SYNTHETIC-C001-001",
        "M001",
        "C002",
        "TXN-C001-001"
    ) is False


def test_wrong_transaction(registry):

    assert verify_payment_link(
        registry,
        "SYNTHETIC-C001-001",
        "M001",
        "C001",
        "TXN-C001-002"
    ) is False


def test_cross_merchant_attribution(registry):

    assert verify_payment_link(
        registry,
        "SYNTHETIC-C005-003",
        "M003",
        "C001",
        "TXN-C005-003"
    ) is False


def test_utm_evidence_not_trusted(registry):

    assert (
        "SYNTHETIC-C005-001"
        not in registry
    )


def test_missing_attribution_not_trusted(registry):

    assert (
        "SYNTHETIC-C005-004"
        not in registry
    )


def test_unsigned_token_not_trusted(registry):

    assert (
        "SYNTHETIC-C005-005"
        not in registry
    )


def test_failed_payment_link_mapping(registry):

    # Mapping verification alone does not
    # establish successful payment status.

    assert verify_payment_link(
        registry,
        "SYNTHETIC-FAILED-001",
        "M001",
        "C001",
        "TXN-FAILED-001"
    ) is True


def test_registry_is_read_only(registry):

    fake_link = TrustedPaymentLink(
        evidence_reference="FAKE",
        merchant_id="M001",
        campaign_id="C001",
        transaction_id="TXN999"
    )

    with pytest.raises(TypeError):

        registry["FAKE"] = fake_link
