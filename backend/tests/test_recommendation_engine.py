import pytest

from copy import deepcopy
from uuid import uuid4

from backend.app.agents.recommendation_engine import (
    generate_recommendations,
)

from backend.app.agents.tools import (
    MerchantTools,
)

from backend.tests.test_agent_tools import (
    db_session,
)


# ==========================================
# Test configuration
# ==========================================

REPORT_ARGUMENTS = {
    "start_date": "2026-12-01",
    "end_date": "2026-12-07",
    "refund_as_of": "2026-12-08",
}


@pytest.fixture
def saved_run(db_session):

    tools = MerchantTools(
        db_session,
        "M001",
    )

    trace = []

    for campaign_id in ("C001", "C002"):

        arguments = {
            **REPORT_ARGUMENTS,
            "campaign_id": campaign_id,
        }

        report = tools.execute(
            "get_campaign_intelligence",
            arguments,
        )

        trace.append(
            {
                "tool":
                    "get_campaign_intelligence",

                "arguments": arguments,

                "result": report,
            }
        )

    return {
        "run_id": str(uuid4()),

        "merchant_id": "M001",

        "status": "completed",

        "result": {
            "status": "completed",
            "tool_calls": trace,
        },
    }


def recommend(saved_run):

    return generate_recommendations(
        saved_run,
        "M001",
        **REPORT_ARGUMENTS,
    )


# ==========================================
# 1. Negative contribution recommendation
# ==========================================

def test_loss_making_campaign(saved_run):

    result = recommend(saved_run)

    assert result["recommendation_count"] == 1

    recommendation = (
        result["recommendations"][0]
    )

    assert recommendation["campaign_id"] == "C002"

    assert recommendation["status"] == (
        "PENDING_APPROVAL"
    )

    assert recommendation["action"] == (
        "REDUCE_BUDGET_PERCENT"
    )

    assert recommendation[
        "budget_reduction_percent"
    ] == 20

    assert recommendation[
        "requires_approval"
    ] is True

    assert recommendation[
        "execution_mode"
    ] == "SIMULATION_ONLY"

    assert recommendation["evidence"][
        "contribution_after_ads"
    ] == "-308.00"


# ==========================================
# 2. Profitable campaign is excluded
# ==========================================

def test_profitable_campaign_excluded(
    saved_run,
):

    saved_run["result"]["tool_calls"] = [
        saved_run["result"]["tool_calls"][0]
    ]

    result = recommend(saved_run)

    assert result["recommendation_count"] == 0


# ==========================================
# 3. Merchant isolation
# ==========================================

def test_cross_merchant_evidence(saved_run):

    saved_run["result"]["tool_calls"][1][
        "result"
    ]["merchant_id"] = "M002"

    with pytest.raises(
        ValueError,
        match="Merchant evidence mismatch",
    ):

        recommend(saved_run)


# ==========================================
# 4. Duplicate tool evidence
# ==========================================

def test_duplicate_evidence(saved_run):

    trace = saved_run["result"]["tool_calls"]

    trace.append(
        deepcopy(trace[1])
    )

    result = recommend(saved_run)

    assert result["recommendation_count"] == 1


# ==========================================
# 5. Pending refunds
# ==========================================

def test_pending_refunds_block_recommendation(
    saved_run,
):

    saved_run["result"]["tool_calls"][1][
        "result"
    ]["pending_refunds"] = "100.00"

    result = recommend(saved_run)

    assert result["recommendation_count"] == 0


# ==========================================
# 6. Insufficient verified orders
# ==========================================

def test_insufficient_verified_orders(
    saved_run,
):

    saved_run["result"]["tool_calls"][1][
        "result"
    ]["verified_paid_orders"] = 1

    result = recommend(saved_run)

    assert result["recommendation_count"] == 0


# ==========================================
# 7. Reporting window mismatch
# ==========================================

def test_reporting_window_mismatch(
    saved_run,
):

    result = generate_recommendations(
        saved_run,
        "M001",
        start_date="2026-12-02",
        end_date="2026-12-07",
        refund_as_of="2026-12-08",
    )

    assert result["recommendation_count"] == 0


# ==========================================
# 8. Incomplete agent execution
# ==========================================

def test_incomplete_execution(saved_run):

    saved_run["status"] = "paused"

    with pytest.raises(
        ValueError,
        match="Agent execution is not completed",
    ):

        recommend(saved_run)


# ==========================================
# 9. Missing break-even ROAS
# ==========================================

def test_missing_break_even_roas(saved_run):

    saved_run["result"]["tool_calls"][1][
        "result"
    ]["profitability"][
        "break_even_roas"
    ] = None

    result = recommend(saved_run)

    assert result["recommendation_count"] == 0


# ==========================================
# 10. Stable recommendation identity
# ==========================================

def test_stable_recommendation_id(saved_run):

    first = recommend(saved_run)

    second = recommend(saved_run)

    assert (
        first["recommendations"][0][
            "recommendation_id"
        ]
        ==
        second["recommendations"][0][
            "recommendation_id"
        ]
    )