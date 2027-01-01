
import pytest

from sqlalchemy.orm import Session

from backend.app.database.connection import (
    Base,
    create_database_engine
)

from backend.app.database.seed_data import (
    seed_database
)

from backend.app.models import (
    AttributionLink,
    PaymentTransaction
)

from backend.app.services.attribution import (
    classify_payment,
    classify_merchant_payments,
    summarize_attribution
)

from backend.app.services.trusted_evidence import (
    build_synthetic_registry
)

from backend.app.services.attribution_security import (
    AttributionPayload,
    sign_attribution
)


TEST_KEY = b"a" * 32


# ==================================================
# TEST FIXTURES
# ==================================================

@pytest.fixture
def session():

    engine = create_database_engine(
        "sqlite:///:memory:"
    )

    Base.metadata.create_all(engine)

    try:

        with Session(engine) as db:

            seed_database(db)

            db.commit()

            yield db

    finally:

        engine.dispose()


@pytest.fixture
def registry():

    return build_synthetic_registry()


# ==================================================
# PAYMENT CLASSIFICATION TESTS
# ==================================================

def test_valid_payment_attribution(
    session, registry
):

    result = classify_payment(
        session,
        "M001",
        "TXN-C001-001",
        registry
    )

    assert result.classification == "VERIFIED"

    assert result.reason == "TRUSTED_PAYMENT_LINK"

    assert result.campaign_id == "C001"

    assert result.amount_paise == 150000


@pytest.mark.parametrize(
    "merchant_id,transaction_id,expected_reason",
    [
        (
            "M003",
            "TXN-C005-001",
            "UNSUPPORTED_EVIDENCE"
        ),
        (
            "M003",
            "TXN-C005-002",
            "ATTRIBUTION_EXPIRED"
        ),
        (
            "M003",
            "TXN-C005-003",
            "CROSS_MERCHANT_ATTRIBUTION"
        ),
        (
            "M003",
            "TXN-C005-004",
            "NO_ATTRIBUTION_EVIDENCE"
        ),
        (
            "M003",
            "TXN-C005-005",
            "SIGNATURE_KEY_UNAVAILABLE"
        ),
        (
            "M003",
            "TXN-UNATTRIBUTED-001",
            "NO_ATTRIBUTION_EVIDENCE"
        )
    ]
)
def test_unattributed_scenarios(
    session,
    registry,
    merchant_id,
    transaction_id,
    expected_reason
):

    result = classify_payment(
        session,
        merchant_id,
        transaction_id,
        registry
    )

    assert result.classification == "UNATTRIBUTED"

    assert result.reason == expected_reason

    assert result.campaign_id is None


@pytest.mark.parametrize(
    "merchant_id,transaction_id",
    [
        ("M001", "TXN-FAILED-001"),
        ("M002", "TXN-PENDING-001")
    ]
)
def test_unsettled_payment_excluded(
    session,
    registry,
    merchant_id,
    transaction_id
):

    result = classify_payment(
        session,
        merchant_id,
        transaction_id,
        registry
    )

    assert result.classification == "EXCLUDED"

    assert result.reason == "PAYMENT_NOT_SETTLED"


def test_cross_merchant_transaction_access(
    session, registry
):

    with pytest.raises(ValueError):

        classify_payment(
            session,
            "M001",
            "TXN-C003-001",
            registry
        )


def test_unknown_transaction(
    session, registry
):

    with pytest.raises(ValueError):

        classify_payment(
            session,
            "M001",
            "UNKNOWN",
            registry
        )


# ==================================================
# ATTRIBUTION WINDOW TESTS
# ==================================================

def test_payment_before_evidence(
    session, registry
):

    link = session.get(
        AttributionLink,
        "ATT-C001-001"
    )

    payment = session.get(
        PaymentTransaction,
        "TXN-C001-001"
    )

    link.issued_at_epoch = (
        payment.created_at_epoch + 60
    )

    link.expires_at_epoch = (
        link.issued_at_epoch + 3600
    )

    session.commit()

    result = classify_payment(
        session,
        "M001",
        "TXN-C001-001",
        registry
    )

    assert result.reason == "PAYMENT_BEFORE_EVIDENCE"


def test_excessive_attribution_window(
    session, registry
):

    link = session.get(
        AttributionLink,
        "ATT-C001-001"
    )

    link.expires_at_epoch = (
        link.issued_at_epoch
        + 8 * 24 * 60 * 60
    )

    session.commit()

    result = classify_payment(
        session,
        "M001",
        "TXN-C001-001",
        registry
    )

    assert result.reason == "ATTRIBUTION_WINDOW_TOO_LONG"


def test_exact_expiry_boundary(
    session, registry
):

    link = session.get(
        AttributionLink,
        "ATT-C001-001"
    )

    payment = session.get(
        PaymentTransaction,
        "TXN-C001-001"
    )

    payment.created_at_epoch = (
        link.expires_at_epoch
    )

    session.commit()

    result = classify_payment(
        session,
        "M001",
        "TXN-C001-001",
        registry
    )

    assert result.reason == "ATTRIBUTION_EXPIRED"


# ==================================================
# TRUSTED EVIDENCE AND SIGNATURE TESTS
# ==================================================

def test_tampered_payment_link(
    session, registry
):

    link = session.get(
        AttributionLink,
        "ATT-C001-001"
    )

    link.evidence_reference = (
        "SYNTHETIC-C001-002"
    )

    session.commit()

    result = classify_payment(
        session,
        "M001",
        "TXN-C001-001",
        registry
    )

    assert result.classification == "UNATTRIBUTED"

    assert result.reason == (
        "PAYMENT_LINK_VERIFICATION_FAILED"
    )


def test_invalid_signed_token(
    session, registry
):

    result = classify_payment(
        session,
        "M003",
        "TXN-C005-005",
        registry,
        TEST_KEY
    )

    assert result.classification == "UNATTRIBUTED"

    assert result.reason == "INVALID_SIGNATURE"


def test_valid_signed_token(
    session, registry
):

    link = session.get(
        AttributionLink,
        "ATT-C005-005"
    )

    payload = AttributionPayload(
        merchant_id="M003",
        campaign_id="C005",
        transaction_id="TXN-C005-005",
        issued_at_epoch=link.issued_at_epoch,
        expires_at_epoch=link.expires_at_epoch
    )

    link.evidence_reference = sign_attribution(
        payload,
        TEST_KEY
    )

    session.commit()

    result = classify_payment(
        session,
        "M003",
        "TXN-C005-005",
        registry,
        TEST_KEY
    )

    assert result.classification == "VERIFIED"

    assert result.reason == "VALID_SIGNED_TOKEN"

    assert result.campaign_id == "C005"


def test_tampered_signed_token(
    session, registry
):

    link = session.get(
        AttributionLink,
        "ATT-C005-005"
    )

    payload = AttributionPayload(
        merchant_id="M003",
        campaign_id="C005",
        transaction_id="TXN-C005-005",
        issued_at_epoch=link.issued_at_epoch,
        expires_at_epoch=link.expires_at_epoch
    )

    link.evidence_reference = sign_attribution(
        payload,
        TEST_KEY
    )

    link.campaign_id = "C006"

    session.commit()

    result = classify_payment(
        session,
        "M003",
        "TXN-C005-005",
        registry,
        TEST_KEY
    )

    assert result.classification == "UNATTRIBUTED"

    assert result.reason == "INVALID_SIGNATURE"


# ==================================================
# DUPLICATE COLLECTION TEST
# ==================================================

def test_duplicate_settled_order(
    session, registry
):

    original = session.get(
        PaymentTransaction,
        "TXN-C001-001"
    )

    duplicate = PaymentTransaction(
        transaction_id="TXN-DUPLICATE-001",
        merchant_id=original.merchant_id,
        order_id=original.order_id,
        amount_paise=original.amount_paise,
        payment_method="UPI",
        status="SETTLED",
        created_at_epoch=original.created_at_epoch
    )

    session.add(duplicate)

    session.commit()

    for transaction_id in [
        "TXN-C001-001",
        "TXN-DUPLICATE-001"
    ]:

        result = classify_payment(
            session,
            "M001",
            transaction_id,
            registry
        )

        assert result.classification == "UNATTRIBUTED"

        assert result.reason == (
            "DUPLICATE_SETTLED_ORDER"
        )


# ==================================================
# MERCHANT ATTRIBUTION SUMMARY TESTS
# ==================================================

def test_meera_attribution_summary(
    session, registry
):

    result = summarize_attribution(
        session,
        "M001",
        registry
    )

    assert result.verified_transactions == 15

    assert result.unattributed_transactions == 0

    assert result.excluded_transactions == 1

    assert result.verified_revenue_paise == 1980000

    assert result.campaign_revenue_paise == {
        "C001": 1800000,
        "C002": 180000
    }


def test_aarav_attribution_summary(
    session, registry
):

    result = summarize_attribution(
        session,
        "M002",
        registry
    )

    assert result.verified_transactions == 16

    assert result.unattributed_transactions == 0

    assert result.excluded_transactions == 1

    assert result.verified_revenue_paise == 2100000


def test_vikram_attribution_summary(
    session, registry
):

    result = summarize_attribution(
        session,
        "M003",
        registry
    )

    assert result.verified_transactions == 18

    assert result.unattributed_transactions == 7

    assert result.excluded_transactions == 0

    assert result.verified_revenue_paise == 645000

    assert result.unattributed_revenue_paise == 325000

    assert result.campaign_revenue_paise == {
        "C005": 120000,
        "C006": 525000
    }


def test_total_classification_counts(
    session, registry
):

    results = []

    for merchant_id in [
        "M001", "M002", "M003"
    ]:

        results.extend(
            classify_merchant_payments(
                session,
                merchant_id,
                registry
            )
        )

    assert len(results) == 58

    assert sum(
        r.classification == "VERIFIED"
        for r in results
    ) == 49

    assert sum(
        r.classification == "UNATTRIBUTED"
        for r in results
    ) == 7

    assert sum(
        r.classification == "EXCLUDED"
        for r in results
    ) == 2


def test_total_financial_reconciliation(
    session, registry
):

    summaries = [
        summarize_attribution(
            session,
            merchant_id,
            registry
        )
        for merchant_id in [
            "M001", "M002", "M003"
        ]
    ]

    verified = sum(
        s.verified_revenue_paise
        for s in summaries
    )

    unattributed = sum(
        s.unattributed_revenue_paise
        for s in summaries
    )

    assert verified == 4725000

    assert unattributed == 325000

    assert verified + unattributed == 5050000


def test_unknown_merchant(
    session, registry
):

    with pytest.raises(ValueError):

        summarize_attribution(
            session,
            "UNKNOWN",
            registry
        )
