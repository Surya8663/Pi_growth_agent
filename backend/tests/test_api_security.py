import pytest

from backend.tests.test_api import client


M001_KEY = "a" * 43
M002_KEY = "b" * 43
M003_KEY = "c" * 43

BASE_URL = "/api/v1"

REPORT_PARAMS = {
    "start_date": "2026-12-01",
    "end_date": "2026-12-07",
    "refund_as_of": "2026-12-08",
}


def auth_headers(key=M001_KEY):
    return {"X-API-Key": key}


# -------------------------------------------------
# Authentication tests
# -------------------------------------------------

@pytest.mark.parametrize(
    "endpoint",
    [
        "/merchants",
        "/merchants/M001",
        "/merchants/M001/campaigns",
        "/merchants/M001/payments/summary",
        "/merchants/M001/attribution",
        "/merchants/M001/campaigns/C001/intelligence",
    ],
)
def test_protected_endpoints_require_authentication(
    client, endpoint
):
    response = client.get(
        f"{BASE_URL}{endpoint}",
        params=REPORT_PARAMS,
    )

    assert response.status_code == 401


# -------------------------------------------------
# Merchant isolation tests
# -------------------------------------------------

@pytest.mark.parametrize(
    "endpoint",
    [
        "/merchants/M002",
        "/merchants/M002/campaigns",
        "/merchants/M002/payments/summary",
        "/merchants/M002/attribution",
        "/merchants/M002/campaigns/C003/intelligence",
    ],
)
def test_cross_merchant_data_isolation(
    client, endpoint
):
    response = client.get(
        f"{BASE_URL}{endpoint}",
        headers=auth_headers(M001_KEY),
        params=REPORT_PARAMS,
    )

    assert response.status_code == 403


@pytest.mark.parametrize(
    "key, expected_merchant",
    [
        (M002_KEY, "M002"),
        (M003_KEY, "M003"),
    ],
)
def test_merchant_identity_isolation(
    client, key, expected_merchant
):
    response = client.get(
        f"{BASE_URL}/merchants",
        headers=auth_headers(key),
    )

    assert response.status_code == 200

    data = response.json()

    assert len(data) == 1
    assert data[0]["merchant_id"] == expected_merchant


# -------------------------------------------------
# Campaign ownership tests
# -------------------------------------------------

@pytest.mark.parametrize(
    "campaign_id",
    ["C003", "C999"],
)
def test_inaccessible_campaign(
    client, campaign_id
):
    response = client.get(
        f"{BASE_URL}/merchants/M001/"
        f"campaigns/{campaign_id}/intelligence",
        headers=auth_headers(),
        params=REPORT_PARAMS,
    )

    assert response.status_code == 404


# -------------------------------------------------
# Reporting date validation tests
# -------------------------------------------------

@pytest.mark.parametrize(
    "params",
    [
        {
            "start_date": "2026-12-07",
            "end_date": "2026-12-01",
            "refund_as_of": "2026-12-08",
        },
        {
            "start_date": "2026-12-01",
            "end_date": "2026-12-07",
            "refund_as_of": "2026-12-05",
        },
        {
            "start_date": "invalid-date",
            "end_date": "2026-12-07",
            "refund_as_of": "2026-12-08",
        },
        {
            "start_date": "2026-12-01",
            "end_date": "2026-12-07",
        },
        {
            "start_date": "2026-12-01",
            "end_date": "2027-03-01",
            "refund_as_of": "2027-03-01",
        },
    ],
)
def test_invalid_reporting_parameters(
    client, params
):
    response = client.get(
        f"{BASE_URL}/merchants/M001/"
        "campaigns/C001/intelligence",
        headers=auth_headers(),
        params=params,
    )

    assert response.status_code == 422


# -------------------------------------------------
# API configuration security tests
# -------------------------------------------------

def test_missing_token_configuration(
    client, monkeypatch
):
    monkeypatch.delenv(
        "PI_DEMO_TOKEN_M003",
        raising=False,
    )

    response = client.get(
        f"{BASE_URL}/merchants",
        headers=auth_headers(),
    )

    assert response.status_code == 503


def test_short_token_configuration(
    client, monkeypatch
):
    monkeypatch.setenv(
        "PI_DEMO_TOKEN_M003",
        "short-key",
    )

    response = client.get(
        f"{BASE_URL}/merchants",
        headers=auth_headers(),
    )

    assert response.status_code == 503


def test_duplicate_token_configuration(
    client, monkeypatch
):
    monkeypatch.setenv(
        "PI_DEMO_TOKEN_M002",
        M001_KEY,
    )

    response = client.get(
        f"{BASE_URL}/merchants",
        headers=auth_headers(),
    )

    assert response.status_code == 503


# -------------------------------------------------
# Payment reconciliation API tests
# -------------------------------------------------

def test_payment_summary_reconciliation(client):
    response = client.get(
        f"{BASE_URL}/merchants/M002/payments/summary",
        headers=auth_headers(M002_KEY),
    )

    assert response.status_code == 200

    data = response.json()

    assert data["merchant_id"] == "M002"
    assert data["settled_transactions"] == 16

    assert data["gross_collections_paise"] == 2100000
    assert data["successful_refunds_paise"] == 470000
    assert data["pending_refunds_paise"] == 30000
    assert data["net_collections_paise"] == 1630000

    assert (
        data["gross_collections_paise"]
        - data["successful_refunds_paise"]
        == data["net_collections_paise"]
    )


# -------------------------------------------------
# Attribution API reconciliation tests
# -------------------------------------------------

def test_attribution_summary_reconciliation(client):
    response = client.get(
        f"{BASE_URL}/merchants/M003/attribution",
        headers=auth_headers(M003_KEY),
    )

    assert response.status_code == 200

    data = response.json()

    assert data["merchant_id"] == "M003"
    assert data["verified_transactions"] == 18
    assert data["unattributed_transactions"] == 7

    assert data["verified_revenue_paise"] == 645000
    assert data["unattributed_revenue_paise"] == 325000

    assert (
        data["verified_revenue_paise"]
        + data["unattributed_revenue_paise"]
        == 970000
    )

    assert sum(
        data["campaign_revenue_paise"].values()
    ) == data["verified_revenue_paise"]