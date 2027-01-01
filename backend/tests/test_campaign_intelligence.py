
from datetime import date
from decimal import Decimal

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
    MerchantCostProfile,
    Refund,
    CampaignMetric
)

from backend.app.services.campaign_intelligence import (
    analyze_campaign,
    analyze_merchant_campaigns
)

from backend.app.services.trusted_evidence import (
    build_synthetic_registry
)


START_DATE = date(2026, 12, 1)

END_DATE = date(2026, 12, 7)

REFUND_AS_OF = date(2026, 12, 8)


# ==================================================
# FIXTURES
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


def report(
    session,
    registry,
    merchant_id,
    campaign_id,
    start_date=START_DATE,
    end_date=END_DATE,
    refund_as_of=REFUND_AS_OF
):

    return analyze_campaign(
        session=session,
        merchant_id=merchant_id,
        campaign_id=campaign_id,
        start_date=start_date,
        end_date=end_date,
        refund_as_of=refund_as_of,
        registry=registry
    )


# ==================================================
# CAMPAIGN FINANCIAL ACCURACY
# ==================================================

@pytest.mark.parametrize(
    "merchant_id,campaign_id,expected_contribution",
    [
        ("M001", "C001", "10420.00"),
        ("M001", "C002", "-308.00"),
        ("M002", "C003", "-100.00"),
        ("M002", "C004", "-1110.00"),
        ("M003", "C005", "-136.00"),
        ("M003", "C006", "1711.25")
    ]
)
def test_campaign_contribution(
    session,
    registry,
    merchant_id,
    campaign_id,
    expected_contribution
):

    result = report(
        session,
        registry,
        merchant_id,
        campaign_id
    )

    assert result.profitability is not None

    assert (
        result.profitability.contribution_after_ads
        == Decimal(expected_contribution)
    )


def test_positive_contribution_status(
    session, registry
):

    result = report(
        session, registry, "M001", "C001"
    )

    assert result.profitability_status == (
        "POSITIVE_CONTRIBUTION"
    )


def test_negative_contribution_status(
    session, registry
):

    result = report(
        session, registry, "M001", "C002"
    )

    assert result.profitability_status == (
        "NEGATIVE_CONTRIBUTION"
    )


def test_high_roas_negative_contribution(
    session, registry
):

    result = report(
        session, registry, "M002", "C003"
    )

    assert result.profitability.gross_roas == (
        Decimal("10.71")
    )

    assert (
        result.profitability.contribution_after_ads
        < Decimal("0")
    )


def test_verified_attribution_only(
    session, registry
):

    result = report(
        session, registry, "M003", "C005"
    )

    assert result.verified_paid_orders == 3

    assert result.gross_collections == (
        Decimal("1200.00")
    )


def test_advertising_metrics(
    session, registry
):

    result = report(
        session, registry, "M001", "C001"
    )

    assert result.impressions == 23100

    assert result.clicks == 1155

    assert result.leads == 126

    assert result.ad_spend == Decimal("1400.00")

    assert result.ctr == Decimal("5.00")

    assert result.cpc == Decimal("1.21")

    assert result.cpl == Decimal("11.11")

    assert result.cpa == Decimal("116.67")


# ==================================================
# REFUND VALIDATION
# ==================================================

def test_successful_refunds_reduce_revenue(
    session, registry
):

    result = report(
        session, registry, "M002", "C003"
    )

    assert result.successful_refunds == (
        Decimal("2000.00")
    )

    assert result.profitability.net_revenue == (
        Decimal("13000.00")
    )


def test_pending_refunds_reported_separately(
    session, registry
):

    result = report(
        session, registry, "M002", "C003"
    )

    assert result.pending_refunds == (
        Decimal("300.00")
    )

    assert (
        "PENDING_REFUNDS_MAY_CHANGE_REVENUE"
        in result.warnings
    )


def test_failed_refunds_not_deducted(
    session, registry
):

    result = report(
        session, registry, "M001", "C002"
    )

    assert result.successful_refunds == (
        Decimal("0.00")
    )

    assert result.profitability.net_revenue == (
        Decimal("1800.00")
    )


def test_refund_cutoff(
    session, registry
):

    result = report(
        session,
        registry,
        "M002",
        "C003",
        refund_as_of=END_DATE
    )

    assert result.successful_refunds == (
        Decimal("0.00")
    )

    assert result.pending_refunds == (
        Decimal("0.00")
    )

    assert result.profitability.net_revenue == (
        Decimal("15000.00")
    )


def test_multiple_partial_refunds(
    session, registry
):

    result = report(
        session, registry, "M002", "C004"
    )

    assert result.successful_refunds == (
        Decimal("2700.00")
    )

    assert result.profitability.net_revenue == (
        Decimal("3300.00")
    )


def test_corrupted_refund_data(
    session, registry
):

    refund = session.get(
        Refund,
        "REF001"
    )

    refund.amount_paise = 9999999

    session.commit()

    with pytest.raises(
        ValueError,
        match="Refund records exceed payment amount"
    ):

        report(
            session, registry, "M002", "C003"
        )


# ==================================================
# DATE FILTERING
# ==================================================

def test_single_day_report(
    session, registry
):

    result = report(
        session,
        registry,
        "M001",
        "C001",
        start_date=START_DATE,
        end_date=START_DATE
    )

    assert result.impressions == 3000

    assert result.clicks == 150

    assert result.ad_spend == Decimal("200.00")

    assert result.verified_paid_orders == 1

    assert result.gross_collections == (
        Decimal("1500.00")
    )


def test_invalid_date_range(
    session, registry
):

    with pytest.raises(ValueError):

        report(
            session,
            registry,
            "M001",
            "C001",
            start_date=END_DATE,
            end_date=START_DATE
        )


def test_invalid_refund_cutoff(
    session, registry
):

    with pytest.raises(ValueError):

        report(
            session,
            registry,
            "M001",
            "C001",
            refund_as_of=START_DATE
        )


def test_invalid_date_type(
    session, registry
):

    with pytest.raises(TypeError):

        report(
            session,
            registry,
            "M001",
            "C001",
            start_date="2026-12-01"
        )


# ==================================================
# MISSING AND INCOMPLETE DATA
# ==================================================

def test_missing_cost_profile(
    session, registry
):

    profile = session.get(
        MerchantCostProfile,
        "M001"
    )

    session.delete(profile)

    session.commit()

    result = report(
        session, registry, "M001", "C001"
    )

    assert result.profitability is None

    assert result.profitability_status == (
        "INSUFFICIENT_DATA"
    )

    assert (
        "MISSING_COST_PROFILE"
        in result.warnings
    )


def test_no_campaign_metrics(
    session, registry
):

    result = report(
        session,
        registry,
        "M001",
        "C001",
        start_date=date(2026, 12, 20),
        end_date=date(2026, 12, 21),
        refund_as_of=date(2026, 12, 21)
    )

    assert result.profitability is None

    assert result.ctr is None

    assert result.cpa is None

    assert (
        "NO_CAMPAIGN_METRICS"
        in result.warnings
    )


def test_incomplete_campaign_metrics(
    session, registry
):

    result = report(
        session,
        registry,
        "M001",
        "C001",
        end_date=date(2026, 12, 8)
    )

    assert result.profitability is None

    assert (
        "INCOMPLETE_CAMPAIGN_METRICS"
        in result.warnings
    )


def test_zero_ad_spend(
    session, registry
):

    rows = (
        session.query(CampaignMetric)
        .filter_by(campaign_id="C001")
        .all()
    )

    for row in rows:

        row.spend_paise = 0

    session.commit()

    result = report(
        session, registry, "M001", "C001"
    )

    assert result.profitability.gross_roas is None

    assert (
        "ZERO_AD_SPEND"
        in result.warnings
    )


# ==================================================
# MERCHANT ISOLATION
# ==================================================

def test_cross_merchant_campaign_access(
    session, registry
):

    with pytest.raises(ValueError):

        report(
            session, registry, "M001", "C003"
        )


def test_unknown_campaign(
    session, registry
):

    with pytest.raises(ValueError):

        report(
            session, registry, "M001", "UNKNOWN"
        )


def test_merchant_campaign_reports(
    session, registry
):

    results = analyze_merchant_campaigns(
        session=session,
        merchant_id="M001",
        start_date=START_DATE,
        end_date=END_DATE,
        refund_as_of=REFUND_AS_OF,
        registry=registry
    )

    assert len(results) == 2

    assert [
        item.campaign_id
        for item in results
    ] == ["C001", "C002"]


def test_unknown_merchant(
    session, registry
):

    with pytest.raises(ValueError):

        analyze_merchant_campaigns(
            session=session,
            merchant_id="UNKNOWN",
            start_date=START_DATE,
            end_date=END_DATE,
            refund_as_of=REFUND_AS_OF,
            registry=registry
        )


def test_financial_assumptions_disclosed(
    session, registry
):

    result = report(
        session, registry, "M001", "C001"
    )

    assert (
        "SYNTHETIC_COST_ASSUMPTIONS"
        in result.warnings
    )

    assert (
        "ATTRIBUTION_NOT_CAUSAL_INCREMENTALITY"
        in result.warnings
    )
