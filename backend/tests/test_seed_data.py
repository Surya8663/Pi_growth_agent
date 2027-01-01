
import pytest

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from backend.app.database.connection import (
    Base,
    create_database_engine
)

from backend.app.database.seed_data import (
    seed_database,
    get_dataset_summary
)

from backend.app.models import (
    Campaign,
    CampaignMetric,
    PaymentTransaction,
    Refund,
    AttributionLink
)


# ==================================================
# TEST DATABASE FIXTURE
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


# ==================================================
# DATASET INTEGRITY TESTS
# ==================================================

def test_dataset_counts(session):

    summary = get_dataset_summary(session)

    assert summary == {
        "merchants": 3,
        "cost_profiles": 3,
        "campaigns": 6,
        "campaign_metrics": 42,
        "payments": 58,
        "refunds": 8,
        "attributions": 54
    }


def test_seeding_idempotency(session):

    before = get_dataset_summary(session)

    seed_database(session)

    session.commit()

    after = get_dataset_summary(session)

    assert before == after


# ==================================================
# PAYMENT AND FINANCIAL VALIDATION TESTS
# ==================================================

def test_settled_payment_count(session):

    count = session.scalar(
        select(func.count())
        .select_from(PaymentTransaction)
        .where(
            PaymentTransaction.status == "SETTLED"
        )
    )

    assert count == 56


def test_total_settled_revenue(session):

    total = session.scalar(
        select(
            func.sum(PaymentTransaction.amount_paise)
        ).where(
            PaymentTransaction.status == "SETTLED"
        )
    )

    assert total == 5050000


def test_successful_refund_total(session):

    total = session.scalar(
        select(
            func.sum(Refund.amount_paise)
        ).where(
            Refund.status == "SUCCESS"
        )
    )

    assert total == 470000


def test_pending_refund_total(session):

    total = session.scalar(
        select(
            func.sum(Refund.amount_paise)
        ).where(
            Refund.status == "PENDING"
        )
    )

    assert total == 30000


def test_campaign_spend(session):

    spend = session.scalar(
        select(
            func.sum(CampaignMetric.spend_paise)
        ).where(
            CampaignMetric.campaign_id == "C001"
        )
    )

    assert spend == 140000


# ==================================================
# ATTRIBUTION EDGE CASE TESTS
# ==================================================

def test_cross_merchant_attribution_scenario(session):

    link = session.get(
        AttributionLink,
        "ATT-C005-003"
    )

    campaign = session.get(
        Campaign,
        link.campaign_id
    )

    payment = session.get(
        PaymentTransaction,
        link.transaction_id
    )

    assert campaign.merchant_id != payment.merchant_id


def test_expired_attribution_scenario(session):

    link = session.get(
        AttributionLink,
        "ATT-C005-002"
    )

    payment = session.get(
        PaymentTransaction,
        link.transaction_id
    )

    assert payment.created_at_epoch > link.expires_at_epoch


def test_utm_only_scenario(session):

    link = session.get(
        AttributionLink,
        "ATT-C005-001"
    )

    assert link.source == "UTM"


def test_missing_attribution_scenario(session):

    link = session.scalar(
        select(AttributionLink).where(
            AttributionLink.transaction_id
            == "TXN-C005-004"
        )
    )

    assert link is None


def test_failed_payment_scenario(session):

    payment = session.get(
        PaymentTransaction,
        "TXN-FAILED-001"
    )

    assert payment.status == "FAILED"


def test_partial_refunds_scenario(session):

    total = session.scalar(
        select(
            func.sum(Refund.amount_paise)
        ).where(
            Refund.transaction_id == "TXN-C004-003",
            Refund.status == "SUCCESS"
        )
    )

    assert total == 70000


def test_unverified_signed_token_scenario(session):

    link = session.get(
        AttributionLink,
        "ATT-C005-005"
    )

    assert link.source == "SIGNED_TOKEN"

    assert link.evidence_reference.startswith(
        "SYNTHETIC-"
    )
