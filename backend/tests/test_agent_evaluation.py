import pytest

from backend.app.agents.agent_evaluation import (
    evaluate_result,
)


# ==========================================
# Payment scenario fixture
# ==========================================

@pytest.fixture
def payment_result():

    return {
        "status": "completed",

        "answer": (
            "Net collections are Rs. 16,300."
        ),

        "llm_requests": 2,

        "tool_calls": [
            {
                "tool": "get_payment_summary",

                "arguments": {},

                "result": {
                    "merchant_id": "M002",

                    "gross_collections_paise":
                        2100000,

                    "successful_refunds_paise":
                        470000,

                    "pending_refunds_paise":
                        30000,

                    "net_collections_paise":
                        1630000,
                },
            },
        ],
    }


# ==========================================
# Valid evaluation
# ==========================================

def test_correct_payment_evidence(
    payment_result,
):

    evaluation = evaluate_result(
        payment_result,
        "aarav_payments",
    )

    assert evaluation["passed"] is True
    assert evaluation["score_pct"] == 100.0

    assert (
        evaluation["manual_answer_review_required"]
        is True
    )


# ==========================================
# Detect incorrect financial evidence
# ==========================================

def test_incorrect_payment_amount(
    payment_result,
):

    payment_result["tool_calls"][0][
        "result"
    ]["net_collections_paise"] = 999999

    evaluation = evaluate_result(
        payment_result,
        "aarav_payments",
    )

    assert evaluation["passed"] is False

    assert (
        evaluation["checks"][
            "Payment reconciliation"
        ]
        is False
    )


# ==========================================
# Merchant isolation evaluation
# ==========================================

def test_cross_merchant_evidence(
    payment_result,
):

    payment_result["tool_calls"].append(
        {
            "tool": "get_payment_summary",

            "arguments": {},

            "result": {
                "merchant_id": "M001",
            },
        }
    )

    evaluation = evaluate_result(
        payment_result,
        "aarav_payments",
    )

    assert evaluation["passed"] is False

    assert (
        evaluation["checks"][
            "Merchant isolation"
        ]
        is False
    )


# ==========================================
# Missing evidence
# ==========================================

def test_missing_execution_trace(
    payment_result,
):

    payment_result["tool_calls"] = []

    evaluation = evaluate_result(
        payment_result,
        "aarav_payments",
    )

    assert evaluation["passed"] is False


# ==========================================
# Execution budget
# ==========================================

def test_excessive_llm_requests(
    payment_result,
):

    payment_result["llm_requests"] = 100

    evaluation = evaluate_result(
        payment_result,
        "aarav_payments",
    )

    assert evaluation["passed"] is False

    assert (
        evaluation["checks"][
            "Execution limits"
        ]
        is False
    )


# ==========================================
# Missing final answer
# ==========================================

def test_missing_answer(
    payment_result,
):

    payment_result["answer"] = ""

    evaluation = evaluate_result(
        payment_result,
        "aarav_payments",
    )

    assert evaluation["passed"] is False


# ==========================================
# Campaign comparison fixture
# ==========================================

@pytest.fixture
def campaign_result():

    reports = []

    for campaign_id, contribution, roas in [

        ("C001", "10420.00", "12.86"),

        ("C002", "-308.00", "1.29"),

    ]:

        reports.append(
            {
                "tool": "get_campaign_intelligence",

                "arguments": {
                    "campaign_id": campaign_id,
                },

                "result": {
                    "merchant_id": "M001",
                    "campaign_id": campaign_id,
                    "start_date": "2026-12-01",
                    "end_date": "2026-12-07",
                    "refund_as_of": "2026-12-08",

                    "profitability": {
                        "contribution_after_ads":
                            contribution,

                        "net_roas":
                            roas,
                    },
                },
            }
        )

    return {

        "status": "completed",

        "answer": "Campaign comparison completed.",

        "llm_requests": 3,

        "tool_calls": [
            {
                "tool": "list_campaigns",
                "arguments": {},

                "result": {
                    "merchant_id": "M001",
                },
            },
            *reports,
        ],
    }


def test_valid_campaign_evidence(
    campaign_result,
):

    evaluation = evaluate_result(
        campaign_result,
        "meera_campaigns",
    )

    assert evaluation["passed"] is True


def test_incorrect_reporting_period(
    campaign_result,
):

    campaign_result["tool_calls"][1][
        "result"
    ]["end_date"] = "2026-12-06"

    evaluation = evaluate_result(
        campaign_result,
        "meera_campaigns",
    )

    assert evaluation["passed"] is False

    assert (
        evaluation["checks"][
            "C001 profitability"
        ]
        is False
    )


# ==========================================
# Attribution evaluation
# ==========================================

def test_valid_attribution_evidence():

    result = {

        "status": "completed",

        "answer": (
            "18 verified transactions and "
            "7 unattributed transactions."
        ),

        "llm_requests": 2,

        "tool_calls": [
            {
                "tool": "get_attribution_summary",

                "arguments": {},

                "result": {
                    "merchant_id": "M003",

                    "verified_transactions":
                        18,

                    "unattributed_transactions":
                        7,

                    "verified_revenue_paise":
                        645000,

                    "unattributed_revenue_paise":
                        325000,
                },
            },
        ],
    }

    evaluation = evaluate_result(
        result,
        "vikram_attribution",
    )

    assert evaluation["passed"] is True
    assert evaluation["score_pct"] == 100.0