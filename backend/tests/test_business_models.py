
from datetime import date

import pytest

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.database.connection import (
    Base,
    create_database_engine
)

from backend.app.models import (
    Merchant,
    Campaign,
    MerchantCostProfile,
    CampaignMetric,
    PaymentTransaction,
    Refund,
    AttributionLink
)


@pytest.fixture
def session():

    engine = create_database_engine(
        "sqlite:///:memory:"
    )

    Base.metadata.create_all(engine)

    try:
        with Session(engine) as db:

            db.add(
                Merchant(
                    merchant_id="M001",
                    business_name="Test Merchant",
                    business_category="Retail",
                    city="Bengaluru"
                )
            )

            db.commit()

            db.add(
                Campaign(
                    campaign_id="C001",
                    merchant_id="M001",
                    campaign_name="Test Campaign",
                    platform="META",
                    daily_budget_paise=50000,
                    status="ACTIVE"
                )
            )

            db.commit()

            yield db

    finally:
        engine.dispose()


def create_payment(**overrides):

    values = {
        "transaction_id": "TXN001",
        "merchant_id": "M001",
        "order_id": "ORD001",
        "amount_paise": 150000,
        "payment_method": "UPI",
        "status": "SETTLED",
        "created_at_epoch": 1767225600
    }

    values.update(overrides)

    return PaymentTransaction(**values)


def create_metric(**overrides):

    values = {
        "campaign_id": "C001",
        "metric_date": date(2026, 1, 1),
        "impressions": 10000,
        "clicks": 500,
        "leads": 50,
        "spend_paise": 100000
    }

    values.update(overrides)

    return CampaignMetric(**values)


def create_refund(**overrides):

    values = {
        "refund_id": "REF001",
        "transaction_id": "TXN001",
        "amount_paise": 50000,
        "status": "SUCCESS",
        "created_at_epoch": 1767312000
    }

    values.update(overrides)

    return Refund(**values)


def create_attribution(**overrides):

    values = {
        "attribution_id": "ATT001",
        "campaign_id": "C001",
        "transaction_id": "TXN001",
        "source": "PAYMENT_LINK",
        "evidence_reference": "SYNTHETIC_LINK_001",
        "issued_at_epoch": 1767220000,
        "expires_at_epoch": 1767824800
    }

    values.update(overrides)

    return AttributionLink(**values)


def insert_payment(session):

    session.add(create_payment())
    session.commit()


def assert_rejected(session, record):

    session.add(record)

    with pytest.raises(IntegrityError):
        session.commit()

    session.rollback()


def test_create_cost_profile(session):

    profile = MerchantCostProfile(
        merchant_id="M001",
        cogs_bps=3500,
        payment_fee_bps=100,
        fulfilment_cost_paise=2000
    )

    session.add(profile)
    session.commit()

    saved = session.get(
        MerchantCostProfile, "M001"
    )

    assert saved.cogs_bps == 3500


def test_invalid_cost_percentage(session):

    assert_rejected(
        session,
        MerchantCostProfile(
            merchant_id="M001",
            cogs_bps=12000,
            payment_fee_bps=100,
            fulfilment_cost_paise=0
        )
    )


def test_create_campaign_metric(session):

    metric = create_metric()

    session.add(metric)
    session.commit()

    assert metric.metric_id is not None
    assert metric.clicks == 500


def test_duplicate_daily_metric(session):

    session.add(create_metric())
    session.commit()

    assert_rejected(
        session,
        create_metric()
    )


def test_invalid_click_count(session):

    assert_rejected(
        session,
        create_metric(clicks=15000)
    )


def test_create_payment(session):

    insert_payment(session)

    payment = session.get(
        PaymentTransaction, "TXN001"
    )

    assert payment.amount_paise == 150000
    assert payment.status == "SETTLED"


def test_negative_payment(session):

    assert_rejected(
        session,
        create_payment(amount_paise=-100)
    )


def test_invalid_payment_status(session):

    assert_rejected(
        session,
        create_payment(status="UNKNOWN")
    )


def test_invalid_payment_merchant(session):

    assert_rejected(
        session,
        create_payment(merchant_id="UNKNOWN")
    )


def test_create_refund(session):

    insert_payment(session)

    session.add(create_refund())
    session.commit()

    refund = session.get(
        Refund, "REF001"
    )

    assert refund.amount_paise == 50000


def test_negative_refund(session):

    insert_payment(session)

    assert_rejected(
        session,
        create_refund(amount_paise=-500)
    )


def test_invalid_refund_transaction(session):

    assert_rejected(
        session,
        create_refund(
            transaction_id="UNKNOWN"
        )
    )


def test_create_attribution(session):

    insert_payment(session)

    session.add(create_attribution())
    session.commit()

    attribution = session.get(
        AttributionLink, "ATT001"
    )

    assert attribution.campaign_id == "C001"


def test_duplicate_transaction_attribution(session):

    insert_payment(session)

    session.add(create_attribution())
    session.commit()

    assert_rejected(
        session,
        create_attribution(
            attribution_id="ATT002"
        )
    )


def test_invalid_attribution_expiry(session):

    insert_payment(session)

    assert_rejected(
        session,
        create_attribution(
            expires_at_epoch=1767210000
        )
    )
