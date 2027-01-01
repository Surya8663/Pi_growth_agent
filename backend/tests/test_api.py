
from decimal import Decimal

import pytest

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.app.main import app

from backend.app.api.dependencies import (
    get_db
)

from backend.app.database.connection import (
    Base,
    create_database_engine
)

from backend.app.database.seed_data import (
    seed_database
)


# ==================================================
# TEST-ONLY AUTHENTICATION KEYS
# ==================================================

M001_KEY = "a" * 43
M002_KEY = "b" * 43
M003_KEY = "c" * 43


# ==================================================
# TEST CLIENT AND ISOLATED DATABASE
# ==================================================

@pytest.fixture
def client(tmp_path, monkeypatch):

    monkeypatch.setenv(
        "PI_DEMO_TOKEN_M001",
        M001_KEY
    )

    monkeypatch.setenv(
        "PI_DEMO_TOKEN_M002",
        M002_KEY
    )

    monkeypatch.setenv(
        "PI_DEMO_TOKEN_M003",
        M003_KEY
    )

    database_path = tmp_path / "test.db"

    test_engine = create_database_engine(
        f"sqlite:///{database_path.as_posix()}"
    )

    Base.metadata.create_all(test_engine)

    with Session(test_engine) as session:

        seed_database(session)

        session.commit()

    def override_get_db():

        with Session(test_engine) as session:

            yield session

    app.dependency_overrides[get_db] = (
        override_get_db
    )

    try:

        with TestClient(app) as test_client:

            yield test_client

    finally:

        app.dependency_overrides.pop(
            get_db, None
        )

        test_engine.dispose()


def headers(key=M001_KEY):

    return {
        "X-API-Key": key
    }


# ==================================================
# HEALTH CHECK
# ==================================================

def test_health_endpoint(client):

    response = client.get("/health")

    assert response.status_code == 200

    assert response.json()["status"] == "ok"

    assert response.json()["mode"] == "simulation"


# ==================================================
# AUTHENTICATION AND AUTHORIZATION
# ==================================================

def test_missing_api_key(client):

    response = client.get(
        "/api/v1/merchants"
    )

    assert response.status_code == 401


def test_invalid_api_key(client):

    response = client.get(
        "/api/v1/merchants",
        headers=headers("invalid-key")
    )

    assert response.status_code == 401


def test_list_authenticated_merchant(client):

    response = client.get(
        "/api/v1/merchants",
        headers=headers()
    )

    assert response.status_code == 200

    data = response.json()

    assert len(data) == 1

    assert data[0]["merchant_id"] == "M001"


def test_cross_merchant_access_denied(client):

    response = client.get(
        "/api/v1/merchants/M002",
        headers=headers()
    )

    assert response.status_code == 403


# ==================================================
# CAMPAIGN RETRIEVAL
# ==================================================

def test_merchant_campaigns_endpoint(client):

    response = client.get(
        "/api/v1/merchants/M001/campaigns",
        headers=headers()
    )

    assert response.status_code == 200

    assert len(response.json()) == 2


# ==================================================
# CAMPAIGN FINANCIAL INTELLIGENCE
# ==================================================

def test_campaign_intelligence_endpoint(client):

    response = client.get(
        "/api/v1/merchants/M001/campaigns/"
        "C001/intelligence",
        headers=headers(),
        params={
            "start_date": "2026-12-01",
            "end_date": "2026-12-07",
            "refund_as_of": "2026-12-08"
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["campaign_id"] == "C001"

    assert Decimal(
        data["gross_collections"]
    ) == Decimal("18000.00")

    assert Decimal(
        data["profitability"]["contribution_after_ads"]
    ) == Decimal("10420.00")

    assert data["profitability_status"] == (
        "POSITIVE_CONTRIBUTION"
    )


# ==================================================
# REQUEST VALIDATION
# ==================================================

def test_invalid_reporting_period(client):

    response = client.get(
        "/api/v1/merchants/M001/campaigns/"
        "C001/intelligence",
        headers=headers(),
        params={
            "start_date": "2026-12-07",
            "end_date": "2026-12-01",
            "refund_as_of": "2026-12-08"
        }
    )

    assert response.status_code == 422
