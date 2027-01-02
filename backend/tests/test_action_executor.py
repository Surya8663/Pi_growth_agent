import pytest

from uuid import uuid4

from backend.app.agents.action_executor import (
    ActionExecutor,
)

from backend.app.agents.tools import (
    MerchantTools,
)

from backend.tests.test_agent_tools import (
    db_session,
)

from backend.tests.test_gemini_client import (
    mock_gemini,
)

from backend.tests.test_recommendation_engine import (
    saved_run,
    REPORT_ARGUMENTS,
)

from backend.tests.test_approval_workflow import (
    approval_context,
    start_approval,
)


# ==========================================
# Test fixture
# ==========================================

@pytest.fixture
def executor(
    tmp_path,
    approval_context,
):

    return ActionExecutor(
        execution_path=(
            tmp_path / "test_executions.db"
        ),
        approval_path=approval_context["path"],
    )


# ==========================================
# Helper: approve recommendation
# ==========================================

def approve_recommendation(
    approval_context,
    db_session,
):

    start_approval(
        approval_context,
        db_session,
    )

    return approval_context[
        "service"
    ].decide(
        "M001",
        approval_context[
            "recommendation_id"
        ],
        "approve",
    )


# ==========================================
# 1. Approved simulation
# ==========================================

def test_approved_budget_simulation(
    executor,
    approval_context,
    db_session,
):

    approve_recommendation(
        approval_context,
        db_session,
    )

    tools = MerchantTools(
        db_session,
        "M001",
    )

    arguments = {
        **REPORT_ARGUMENTS,
        "campaign_id": "C002",
    }

    original_report = tools.execute(
        "get_campaign_intelligence",
        arguments,
    )

    result = executor.execute(
        "M001",
        approval_context["recommendation_id"],
        200000,
    )

    assert result["execution_status"] == (
        "SIMULATED"
    )

    assert result["baseline_budget_paise"] == (
        200000
    )

    assert result["simulated_budget_paise"] == (
        160000
    )

    assert result[
        "planned_budget_difference_paise"
    ] == 40000

    assert result["real_budget_changed"] is False

    # Historical business data must not change.

    updated_report = tools.execute(
        "get_campaign_intelligence",
        arguments,
    )

    assert updated_report == original_report


# ==========================================
# 2. Pending approval blocks execution
# ==========================================

def test_pending_approval_blocks_execution(
    executor,
    approval_context,
    db_session,
):

    start_approval(
        approval_context,
        db_session,
    )

    with pytest.raises(
        RuntimeError,
        match="Merchant approval is required",
    ):

        executor.execute(
            "M001",
            approval_context[
                "recommendation_id"
            ],
            200000,
        )

    assert (
        executor.history("M001")[
            "execution_count"
        ] == 0
    )


# ==========================================
# 3. Rejected approval blocks execution
# ==========================================

def test_rejected_approval_blocks_execution(
    executor,
    approval_context,
    db_session,
):

    start_approval(
        approval_context,
        db_session,
    )

    recommendation_id = approval_context[
        "recommendation_id"
    ]

    approval_context["service"].decide(
        "M001",
        recommendation_id,
        "reject",
    )

    with pytest.raises(
        RuntimeError,
        match="Merchant approval is required",
    ):

        executor.execute(
            "M001",
            recommendation_id,
            200000,
        )

    assert (
        executor.history("M001")[
            "execution_count"
        ] == 0
    )


# ==========================================
# 4. Duplicate execution protection
# ==========================================

def test_duplicate_execution_is_idempotent(
    executor,
    approval_context,
    db_session,
):

    approve_recommendation(
        approval_context,
        db_session,
    )

    recommendation_id = approval_context[
        "recommendation_id"
    ]

    first = executor.execute(
        "M001",
        recommendation_id,
        200000,
    )

    second = executor.execute(
        "M001",
        recommendation_id,
        200000,
    )

    assert first == second

    assert (
        executor.history("M001")[
            "execution_count"
        ] == 1
    )


# ==========================================
# 5. Reject changed baseline budget
# ==========================================

def test_changed_baseline_rejected(
    executor,
    approval_context,
    db_session,
):

    approve_recommendation(
        approval_context,
        db_session,
    )

    recommendation_id = approval_context[
        "recommendation_id"
    ]

    executor.execute(
        "M001",
        recommendation_id,
        200000,
    )

    with pytest.raises(
        RuntimeError,
        match="different baseline budget",
    ):

        executor.execute(
            "M001",
            recommendation_id,
            300000,
        )


# ==========================================
# 6. Execution history persistence
# ==========================================

def test_execution_survives_reopening(
    executor,
    approval_context,
    db_session,
):

    approve_recommendation(
        approval_context,
        db_session,
    )

    recommendation_id = approval_context[
        "recommendation_id"
    ]

    created = executor.execute(
        "M001",
        recommendation_id,
        200000,
    )

    new_executor = ActionExecutor(
        execution_path=executor.execution_path,
        approval_path=approval_context["path"],
    )

    retrieved = new_executor.inspect(
        "M001",
        recommendation_id,
    )

    assert retrieved == created


# ==========================================
# 7. Merchant isolation
# ==========================================

def test_action_merchant_isolation(
    executor,
    approval_context,
    db_session,
):

    approve_recommendation(
        approval_context,
        db_session,
    )

    recommendation_id = approval_context[
        "recommendation_id"
    ]

    executor.execute(
        "M001",
        recommendation_id,
        200000,
    )

    with pytest.raises(
        LookupError,
        match="Action execution not found",
    ):

        executor.inspect(
            "M002",
            recommendation_id,
        )

    with pytest.raises(
        LookupError,
        match="Approval request not found",
    ):

        executor.execute(
            "M002",
            recommendation_id,
            200000,
        )


# ==========================================
# 8. Invalid simulation budget
# ==========================================

def test_invalid_simulation_budget(
    executor,
    approval_context,
):

    recommendation_id = approval_context[
        "recommendation_id"
    ]

    for invalid_budget in (
        -100,
        0,
        99,
        100_000_001,
        2000.5,
        True,
    ):

        with pytest.raises(ValueError):

            executor.execute(
                "M001",
                recommendation_id,
                invalid_budget,
            )


# ==========================================
# 9. Unknown recommendation
# ==========================================

def test_unknown_recommendation(
    executor,
):

    with pytest.raises(
        LookupError,
        match="Approval request not found",
    ):

        executor.execute(
            "M001",
            str(uuid4()),
            200000,
        )


# ==========================================
# 10. Merchant-scoped history
# ==========================================

def test_merchant_execution_history(
    executor,
    approval_context,
    db_session,
):

    approve_recommendation(
        approval_context,
        db_session,
    )

    executor.execute(
        "M001",
        approval_context["recommendation_id"],
        200000,
    )

    meera = executor.history("M001")

    aarav = executor.history("M002")

    assert meera["execution_count"] == 1

    assert aarav["execution_count"] == 0

    assert meera["executions"][0][
        "merchant_id"
    ] == "M001"


# ==========================================
# 11. No additional Gemini inference
# ==========================================

def test_execution_without_llm_requests(
    executor,
    approval_context,
    db_session,
    mock_gemini,
):

    approve_recommendation(
        approval_context,
        db_session,
    )

    executor.execute(
        "M001",
        approval_context["recommendation_id"],
        200000,
    )

    (
        mock_gemini.interactions.create
        .assert_not_called()
    )