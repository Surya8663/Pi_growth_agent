import pytest

from decimal import Decimal

from pydantic import ValidationError
from sqlalchemy.orm import Session

from backend.app.database.connection import (
    Base,
    create_database_engine,
)

from backend.app.database.seed_data import (
    seed_database,
)

from backend.app.agents.tools import (
    MerchantTools,
    get_tool_definitions,
)


REPORT_ARGUMENTS = {
    "campaign_id": "C001",
    "start_date": "2026-12-01",
    "end_date": "2026-12-07",
    "refund_as_of": "2026-12-08",
}


# ==========================================
# Test database fixture
# ==========================================

@pytest.fixture
def db_session(tmp_path):
    database_path = tmp_path / "agent_test.db"

    engine = create_database_engine(
        f"sqlite:///{database_path.as_posix()}"
    )

    Base.metadata.create_all(engine)

    try:
        with Session(engine) as session:
            seed_database(session)
            session.commit()

            yield session

    finally:
        engine.dispose()


@pytest.fixture
def meera_tools(db_session):
    return MerchantTools(
        db_session,
        "M001",
    )


# ==========================================
# Tool discovery
# ==========================================

def test_tool_definitions():
    definitions = get_tool_definitions()

    names = {
        tool["name"]
        for tool in definitions
    }

    assert names == {
        "list_campaigns",
        "get_campaign_intelligence",
        "get_payment_summary",
        "get_attribution_summary",
    }


# ==========================================
# Functional tool tests
# ==========================================

def test_list_campaigns(meera_tools):
    result = meera_tools.execute(
        "list_campaigns",
        {},
    )

    assert result["merchant_id"] == "M001"

    campaign_ids = {
        campaign["campaign_id"]
        for campaign in result["campaigns"]
    }

    assert campaign_ids == {
        "C001",
        "C002",
    }


def test_campaign_intelligence(meera_tools):
    result = meera_tools.execute(
        "get_campaign_intelligence",
        REPORT_ARGUMENTS,
    )

    assert result["campaign_id"] == "C001"

    assert result["verified_paid_orders"] == 12

    assert Decimal(
        result["gross_collections"]
    ) == Decimal("18000.00")

    assert Decimal(
        result["profitability"][
            "contribution_after_ads"
        ]
    ) == Decimal("10420.00")


def test_unprofitable_campaign(meera_tools):
    arguments = {
        **REPORT_ARGUMENTS,
        "campaign_id": "C002",
    }

    result = meera_tools.execute(
        "get_campaign_intelligence",
        arguments,
    )

    contribution = Decimal(
        result["profitability"][
            "contribution_after_ads"
        ]
    )

    assert contribution == Decimal("-308.00")


def test_payment_summary(db_session):
    tools = MerchantTools(
        db_session,
        "M002",
    )

    result = tools.execute(
        "get_payment_summary",
        {},
    )

    assert result["merchant_id"] == "M002"

    assert (
        result["net_collections_paise"]
        == 1630000
    )


def test_attribution_summary(db_session):
    tools = MerchantTools(
        db_session,
        "M003",
    )

    result = tools.execute(
        "get_attribution_summary",
        {},
    )

    assert result["verified_transactions"] == 18
    assert result["unattributed_transactions"] == 7

    assert (
        result["verified_revenue_paise"]
        == 645000
    )


# ==========================================
# Security and validation tests
# ==========================================

def test_merchant_id_injection(meera_tools):
    arguments = {
        **REPORT_ARGUMENTS,
        "merchant_id": "M002",
    }

    with pytest.raises(ValidationError):
        meera_tools.execute(
            "get_campaign_intelligence",
            arguments,
        )


@pytest.mark.parametrize(
    "campaign_id",
    ["C003", "C999"],
)
def test_inaccessible_campaign(
    meera_tools,
    campaign_id,
):
    arguments = {
        **REPORT_ARGUMENTS,
        "campaign_id": campaign_id,
    }

    with pytest.raises(ValueError):
        meera_tools.execute(
            "get_campaign_intelligence",
            arguments,
        )


def test_unknown_tool(meera_tools):
    with pytest.raises(ValueError):
        meera_tools.execute(
            "delete_campaign",
            {},
        )


def test_missing_arguments(meera_tools):
    with pytest.raises(ValidationError):
        meera_tools.execute(
            "get_campaign_intelligence",
            {},
        )


def test_invalid_reporting_period(meera_tools):
    arguments = {
        **REPORT_ARGUMENTS,
        "start_date": "2026-12-07",
        "end_date": "2026-12-01",
    }

    with pytest.raises(ValueError):
        meera_tools.execute(
            "get_campaign_intelligence",
            arguments,
        )


def test_unexpected_arguments(meera_tools):
    with pytest.raises(ValidationError):
        meera_tools.execute(
            "list_campaigns",
            {
                "merchant_id": "M003",
            },
        )