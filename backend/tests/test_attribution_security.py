
from dataclasses import replace

import pytest

from backend.app.services.attribution_security import (
    AttributionPayload,
    canonical_payload,
    sign_attribution,
    verify_attribution_signature
)


# Fixed keys for reproducible tests only.
# Never use these as deployed application secrets.

TEST_KEY = b"a" * 32

WRONG_KEY = b"b" * 32


@pytest.fixture
def payload():

    return AttributionPayload(
        merchant_id="M001",
        campaign_id="C001",
        transaction_id="TXN001",
        issued_at_epoch=1000,
        expires_at_epoch=2000
    )


def test_signature_length(payload):

    signature = sign_attribution(
        payload, TEST_KEY
    )

    assert len(signature) == 64


def test_valid_signature(payload):

    signature = sign_attribution(
        payload, TEST_KEY
    )

    assert verify_attribution_signature(
        payload,
        signature,
        TEST_KEY
    ) is True


def test_deterministic_signature(payload):

    first = sign_attribution(
        payload, TEST_KEY
    )

    second = sign_attribution(
        payload, TEST_KEY
    )

    assert first == second


def test_wrong_secret_key(payload):

    signature = sign_attribution(
        payload, TEST_KEY
    )

    assert verify_attribution_signature(
        payload,
        signature,
        WRONG_KEY
    ) is False


@pytest.mark.parametrize(
    "field,value",
    [
        ("merchant_id", "M002"),
        ("campaign_id", "C003"),
        ("transaction_id", "TXN999"),
        ("issued_at_epoch", 1100),
        ("expires_at_epoch", 3000)
    ]
)
def test_tampered_payload(
    payload, field, value
):

    signature = sign_attribution(
        payload, TEST_KEY
    )

    modified = replace(
        payload,
        **{field: value}
    )

    assert verify_attribution_signature(
        modified,
        signature,
        TEST_KEY
    ) is False


def test_modified_signature(payload):

    signature = sign_attribution(
        payload, TEST_KEY
    )

    replacement = (
        "0" if signature[0] != "0" else "1"
    )

    modified = replacement + signature[1:]

    assert verify_attribution_signature(
        payload,
        modified,
        TEST_KEY
    ) is False


def test_invalid_signature_format(payload):

    assert verify_attribution_signature(
        payload,
        "invalid-signature",
        TEST_KEY
    ) is False


def test_non_hex_signature(payload):

    assert verify_attribution_signature(
        payload,
        "z" * 64,
        TEST_KEY
    ) is False


def test_short_secret_key(payload):

    with pytest.raises(ValueError):

        sign_attribution(
            payload,
            b"short"
        )


def test_invalid_secret_type(payload):

    with pytest.raises(TypeError):

        sign_attribution(
            payload,
            "not-bytes"
        )


def test_invalid_expiry(payload):

    invalid = replace(
        payload,
        expires_at_epoch=500
    )

    with pytest.raises(ValueError):

        sign_attribution(
            invalid,
            TEST_KEY
        )


def test_empty_merchant_id(payload):

    invalid = replace(
        payload,
        merchant_id=""
    )

    with pytest.raises(ValueError):

        sign_attribution(
            invalid,
            TEST_KEY
        )


def test_negative_timestamp(payload):

    invalid = replace(
        payload,
        issued_at_epoch=-100
    )

    with pytest.raises(ValueError):

        sign_attribution(
            invalid,
            TEST_KEY
        )


def test_invalid_timestamp_type(payload):

    invalid = replace(
        payload,
        issued_at_epoch=1000.5
    )

    with pytest.raises(TypeError):

        sign_attribution(
            invalid,
            TEST_KEY
        )


def test_canonical_payload_returns_bytes(payload):

    result = canonical_payload(payload)

    assert isinstance(result, bytes)
