
from datetime import date

import pytest

from sqlalchemy.orm import Session

from backend.app.database.connection import (
    Base,
    create_database_engine
)

from backend.app.database.seed_data import (
    seed_database
)

from backend.app.services.business_data import (
    get_merchant,
    get_cost_profile,
    get_merchant_campaigns,
    get_campaign_performance,
    get_merchant_payment_summary
)

from backend.app.models import MerchantCostProfile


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


def test_get_merchant(session):

    merchant = get_merchant(session, "M001")

    assert merchant.business_category == "Beauty"


def test_unknown_merchant(session):

    with pytest.raises(ValueError):
        get_merchant(session, "UNKNOWN")


def test_get_cost_profile(session):

    profile = get_cost_profile(session, "M001")

    assert profile.cogs_bps == 3000

    assert profile.payment_fee_bps == 100


def test_missing_cost_profile(session):

    profile = session.get(
        MerchantCostProfile,
        "M001"
    )

    session.delete(profile)

    session.commit()

    assert get_cost_profile(
        session, "M001"
    ) is None


def test_merchant_campaigns(session):

    campaigns = get_merchant_campaigns(
        session, "M001"
    )

    assert len(campaigns) == 2

    assert {
        c.campaign_id for c in campaigns
    } == {"C001", "C002"}


def test_campaign_performance(session):

    result = get_campaign_performance(
        session,
        "M001",
        "C001",
        date(2026, 12, 1),
        date(2026, 12, 7)
    )

    assert result.impressions == 23100

    assert result.clicks == 1155

    assert result.leads == 126

    assert result.spend_paise == 140000

    assert result.days_available == 7


def test_single_day_campaign_metrics(session):

    result = get_campaign_performance(
        session,
        "M001",
        "C001",
        date(2026, 12, 1),
        date(2026, 12, 1)
    )

    assert result.impressions == 3000

    assert result.clicks == 150

    assert result.spend_paise == 20000

    assert result.days_available == 1


def test_cross_merchant_campaign_access(session):

    with pytest.raises(ValueError):

        get_campaign_performance(
            session,
            "M001",
            "C003",
            date(2026, 12, 1),
            date(2026, 12, 7)
        )


def test_invalid_date_range(session):

    with pytest.raises(ValueError):

        get_campaign_performance(
            session,
            "M001",
            "C001",
            date(2026, 12, 7),
            date(2026, 12, 1)
        )


def test_empty_date_range(session):

    result = get_campaign_performance(
        session,
        "M001",
        "C001",
        date(2025, 1, 1),
        date(2025, 1, 7)
    )

    assert result.spend_paise == 0

    assert result.days_available == 0


def test_meera_payment_summary(session):

    result = get_merchant_payment_summary(
        session, "M001"
    )

    assert result.settled_transactions == 15

    assert result.paid_orders == 15

    assert result.gross_collections_paise == 1980000

    assert result.net_collections_paise == 1980000

    assert result.failed_transactions == 1


def test_aarav_payment_summary(session):

    result = get_merchant_payment_summary(
        session, "M002"
    )

    assert result.settled_transactions == 16

    assert result.gross_collections_paise == 2100000

    assert result.successful_refunds_paise == 470000

    assert result.pending_refunds_paise == 30000

    assert result.net_collections_paise == 1630000

    assert result.pending_transactions == 1


def test_vikram_payment_summary(session):

    result = get_merchant_payment_summary(
        session, "M003"
    )

    assert result.settled_transactions == 25

    assert result.gross_collections_paise == 970000

    assert result.net_collections_paise == 970000


def test_total_merchant_collections(session):

    results = [
        get_merchant_payment_summary(
            session, merchant_id
        )
        for merchant_id in [
            "M001", "M002", "M003"
        ]
    ]

    gross = sum(
        r.gross_collections_paise
        for r in results
    )

    net = sum(
        r.net_collections_paise
        for r in results
    )

    assert gross == 5050000

    assert net == 4580000
