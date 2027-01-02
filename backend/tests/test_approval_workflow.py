import pytest

from uuid import uuid4

from backend.app.agents.approval_workflow import (
    ApprovalWorkflow,
)

from backend.app.agents.checkpoint_agent import (
    CheckpointGrowthAgent,
)

from backend.app.agents.recommendation_engine import (
    generate_recommendations,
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


# ==========================================
# Test fixture
# ==========================================

@pytest.fixture
def approval_context(
    tmp_path,
    saved_run,
    mock_gemini,
    monkeypatch,
):

    def fake_inspect(
        self,
        session,
        merchant_id,
        run_id,
    ):

        if (
            merchant_id != saved_run["merchant_id"]
            or run_id != saved_run["run_id"]
        ):

            raise LookupError(
                "Execution not found."
            )

        return saved_run

    monkeypatch.setattr(
        CheckpointGrowthAgent,
        "inspect_run",
        fake_inspect,
    )

    generated = generate_recommendations(
        saved_run,
        "M001",
        **REPORT_ARGUMENTS,
    )

    recommendation = (
        generated["recommendations"][0]
    )

    path = (
        tmp_path / "test_approvals.db"
    )

    service = ApprovalWorkflow(
        checkpoint_path=path
    )

    return {
        "service": service,

        "path": path,

        "merchant_id": "M001",

        "run_id": saved_run["run_id"],

        "recommendation_id":
            recommendation[
                "recommendation_id"
            ],
    }


def start_approval(
    context,
    db_session,
):

    return context["service"].start(
        db_session,
        context["merchant_id"],
        context["run_id"],
        context["recommendation_id"],
    )


# ==========================================
# 1. Start and pause for approval
# ==========================================

def test_approval_request_pauses(
    approval_context,
    db_session,
):

    result = start_approval(
        approval_context,
        db_session,
    )

    assert result["status"] == (
        "PENDING_APPROVAL"
    )

    assert result["decision"] is None

    assert result["decided_at"] is None

    assert result["execution_status"] == (
        "NOT_EXECUTED"
    )


# ==========================================
# 2. Approval persistence
# ==========================================

def test_approval_survives_reopening(
    approval_context,
    db_session,
):

    started = start_approval(
        approval_context,
        db_session,
    )

    new_service = ApprovalWorkflow(
        checkpoint_path=approval_context["path"]
    )

    result = new_service.inspect(
        "M001",
        approval_context["recommendation_id"],
    )

    assert result == started


# ==========================================
# 3. Approve recommendation
# ==========================================

def test_approve_recommendation(
    approval_context,
    db_session,
):

    start_approval(
        approval_context,
        db_session,
    )

    result = approval_context[
        "service"
    ].decide(
        "M001",
        approval_context["recommendation_id"],
        "approve",
    )

    assert result["status"] == "APPROVED"

    assert result["decision"] == "approve"

    assert result["decided_at"] is not None

    assert result["execution_status"] == (
        "NOT_EXECUTED"
    )


# ==========================================
# 4. Reject recommendation
# ==========================================

def test_reject_recommendation(
    approval_context,
    db_session,
):

    start_approval(
        approval_context,
        db_session,
    )

    result = approval_context[
        "service"
    ].decide(
        "M001",
        approval_context["recommendation_id"],
        "reject",
    )

    assert result["status"] == "REJECTED"

    assert result["decision"] == "reject"

    assert result["execution_status"] == (
        "NOT_EXECUTED"
    )


# ==========================================
# 5. Duplicate decision protection
# ==========================================

def test_duplicate_approval_is_idempotent(
    approval_context,
    db_session,
):

    start_approval(
        approval_context,
        db_session,
    )

    service = approval_context["service"]

    recommendation_id = (
        approval_context["recommendation_id"]
    )

    first = service.decide(
        "M001",
        recommendation_id,
        "approve",
    )

    second = service.decide(
        "M001",
        recommendation_id,
        "approve",
    )

    assert first == second


# ==========================================
# 6. Conflicting decision protection
# ==========================================

def test_conflicting_decision_rejected(
    approval_context,
    db_session,
):

    start_approval(
        approval_context,
        db_session,
    )

    service = approval_context["service"]

    recommendation_id = (
        approval_context["recommendation_id"]
    )

    service.decide(
        "M001",
        recommendation_id,
        "approve",
    )

    with pytest.raises(
        RuntimeError,
        match="already been finalized",
    ):

        service.decide(
            "M001",
            recommendation_id,
            "reject",
        )


# ==========================================
# 7. Merchant isolation
# ==========================================

def test_approval_merchant_isolation(
    approval_context,
    db_session,
):

    start_approval(
        approval_context,
        db_session,
    )

    service = approval_context["service"]

    recommendation_id = (
        approval_context["recommendation_id"]
    )

    with pytest.raises(
        LookupError,
        match="Approval request not found",
    ):

        service.inspect(
            "M002",
            recommendation_id,
        )

    with pytest.raises(
        LookupError,
        match="Approval request not found",
    ):

        service.decide(
            "M002",
            recommendation_id,
            "approve",
        )


# ==========================================
# 8. Invalid decision
# ==========================================

def test_invalid_approval_decision(
    approval_context,
    db_session,
):

    start_approval(
        approval_context,
        db_session,
    )

    service = approval_context["service"]

    recommendation_id = (
        approval_context["recommendation_id"]
    )

    with pytest.raises(
        ValueError,
        match="Invalid approval decision",
    ):

        service.decide(
            "M001",
            recommendation_id,
            "auto_approve",
        )

    result = service.inspect(
        "M001",
        recommendation_id,
    )

    assert result["status"] == (
        "PENDING_APPROVAL"
    )


# ==========================================
# 9. Unknown approval request
# ==========================================

def test_unknown_approval_request(
    approval_context,
):

    service = approval_context["service"]

    with pytest.raises(
        LookupError,
        match="Approval request not found",
    ):

        service.inspect(
            "M001",
            str(uuid4()),
        )


# ==========================================
# 10. Repeated start preserves decision
# ==========================================

def test_duplicate_start_preserves_approval(
    approval_context,
    db_session,
):

    start_approval(
        approval_context,
        db_session,
    )

    approved = approval_context[
        "service"
    ].decide(
        "M001",
        approval_context["recommendation_id"],
        "approve",
    )

    restarted = start_approval(
        approval_context,
        db_session,
    )

    assert restarted == approved


# ==========================================
# 11. Unknown recommendation ID
# ==========================================

def test_unverified_recommendation_rejected(
    approval_context,
    db_session,
):

    service = approval_context["service"]

    with pytest.raises(
        LookupError,
        match="Recommendation not found",
    ):

        service.start(
            db_session,
            "M001",
            approval_context["run_id"],
            str(uuid4()),
        )