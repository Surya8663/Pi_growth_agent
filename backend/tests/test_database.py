
import pytest

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.database.connection import (
    Base,
    create_database_engine
)

from backend.app.models import Merchant, Campaign


@pytest.fixture
def db_session():

    test_engine = create_database_engine(
        "sqlite:///:memory:"
    )

    Base.metadata.create_all(test_engine)

    try:
        with Session(test_engine) as session:
            yield session

    finally:
        test_engine.dispose()


def create_merchant(session):

    merchant = Merchant(
        merchant_id="M001",
        business_name="Test Salon",
        business_category="Beauty",
        city="Bengaluru"
    )

    session.add(merchant)
    session.commit()

    return merchant


def create_campaign(**overrides):

    values = {
        "campaign_id": "C001",
        "merchant_id": "M001",
        "campaign_name": "Facial Promotion",
        "platform": "META",
        "daily_budget_paise": 50000,
        "status": "ACTIVE"
    }

    values.update(overrides)

    return Campaign(**values)


def test_create_merchant(db_session):

    create_merchant(db_session)

    merchant = db_session.get(
        Merchant, "M001"
    )

    assert merchant is not None
    assert merchant.business_name == "Test Salon"


def test_create_campaign(db_session):

    create_merchant(db_session)

    db_session.add(create_campaign())
    db_session.commit()

    campaign = db_session.get(
        Campaign, "C001"
    )

    assert campaign.merchant_id == "M001"
    assert campaign.daily_budget_paise == 50000


def test_invalid_merchant_reference(db_session):

    db_session.add(
        create_campaign(merchant_id="UNKNOWN")
    )

    with pytest.raises(IntegrityError):
        db_session.commit()

    db_session.rollback()


def test_negative_campaign_budget(db_session):

    create_merchant(db_session)

    db_session.add(
        create_campaign(daily_budget_paise=-100)
    )

    with pytest.raises(IntegrityError):
        db_session.commit()

    db_session.rollback()


def test_invalid_campaign_status(db_session):

    create_merchant(db_session)

    db_session.add(
        create_campaign(status="INVALID")
    )

    with pytest.raises(IntegrityError):
        db_session.commit()

    db_session.rollback()


def test_duplicate_merchant_id(db_session):

    create_merchant(db_session)

    duplicate = Merchant(
        merchant_id="M001",
        business_name="Duplicate",
        business_category="Retail",
        city="Bengaluru"
    )

    db_session.add(duplicate)

    with pytest.raises(IntegrityError):
        db_session.commit()

    db_session.rollback()


def test_merchant_campaign_filter(db_session):

    create_merchant(db_session)

    db_session.add(
        Merchant(
            merchant_id="M002",
            business_name="Another Merchant",
            business_category="Retail",
            city="Bengaluru"
        )
    )

    db_session.commit()

    db_session.add_all([
        create_campaign(),
        create_campaign(
            campaign_id="C002",
            merchant_id="M002"
        )
    ])

    db_session.commit()

    statement = select(Campaign).where(
        Campaign.merchant_id == "M001"
    )

    campaigns = db_session.scalars(
        statement
    ).all()

    assert len(campaigns) == 1
    assert campaigns[0].campaign_id == "C001"
