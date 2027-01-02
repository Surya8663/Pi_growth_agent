import pytest

from uuid import uuid4

from backend.app.agents.checkpoint_agent import (
    CheckpointGrowthAgent,
)

from backend.tests.test_agent_tools import (
    db_session,
)

from backend.tests.test_gemini_client import (
    mock_gemini,
)

from backend.tests.test_tool_calling import (
    make_response,
    make_function_call,
)


# ==========================================
# Test fixtures
# ==========================================

@pytest.fixture
def checkpoint_path(tmp_path):

    return (
        tmp_path / "test_checkpoints.db"
    )


@pytest.fixture
def configured_gemini(mock_gemini):

    mock_gemini.interactions.create.side_effect = [

        make_response(
            steps=[
                make_function_call(
                    name="get_payment_summary",
                    call_id="call_001",
                )
            ],
            tokens=100,
        ),

        make_response(
            text="Payment analysis completed.",
            tokens=150,
        ),
    ]

    return mock_gemini


# ==========================================
# 1. Pause and save execution
# ==========================================

def test_persistent_execution_pauses(
    configured_gemini,
    db_session,
    checkpoint_path,
):

    service = CheckpointGrowthAgent(
        checkpoint_path
    )

    result = service.start(
        db_session,
        "M002",
        "Analyze my payments.",
    )

    assert result["status"] == "paused"

    assert result["llm_requests"] == 1

    assert result["total_tool_calls"] == 0

    assert result["next_nodes"] == ["tools"]

    assert result["pending_tools"] == [
        "get_payment_summary"
    ]

    assert result["result"] is None

    assert checkpoint_path.exists()


# ==========================================
# 2. Recover state using a new agent instance
# ==========================================

def test_checkpoint_survives_reopening(
    configured_gemini,
    db_session,
    checkpoint_path,
):

    first_service = CheckpointGrowthAgent(
        checkpoint_path
    )

    started = first_service.start(
        db_session,
        "M002",
        "Analyze my payments.",
    )

    second_service = CheckpointGrowthAgent(
        checkpoint_path
    )

    retrieved = second_service.inspect_run(
        db_session,
        "M002",
        started["run_id"],
    )

    assert retrieved == started

    assert (
        configured_gemini.interactions.create
        .call_count == 1
    )


# ==========================================
# 3. Resume from saved checkpoint
# ==========================================

def test_resume_persisted_execution(
    configured_gemini,
    db_session,
    checkpoint_path,
):

    started = CheckpointGrowthAgent(
        checkpoint_path
    ).start(
        db_session,
        "M002",
        "Analyze my payments.",
    )

    completed = CheckpointGrowthAgent(
        checkpoint_path
    ).resume(
        db_session,
        "M002",
        started["run_id"],
    )

    assert completed["status"] == "completed"

    assert completed["llm_requests"] == 2

    assert completed["total_tool_calls"] == 1

    assert completed["next_nodes"] == []

    assert (
        completed["result"]["total_tokens"]
        == 250
    )

    assert (
        completed["result"]["tool_calls"][0]
        ["result"]["merchant_id"]
        == "M002"
    )

    assert (
        configured_gemini.interactions.create
        .call_count == 2
    )


# ==========================================
# 4. Completed execution is not repeated
# ==========================================

def test_completed_execution_is_not_repeated(
    configured_gemini,
    db_session,
    checkpoint_path,
):

    service = CheckpointGrowthAgent(
        checkpoint_path
    )

    started = service.start(
        db_session,
        "M002",
        "Analyze my payments.",
    )

    first_result = service.resume(
        db_session,
        "M002",
        started["run_id"],
    )

    second_result = service.resume(
        db_session,
        "M002",
        started["run_id"],
    )

    assert first_result == second_result

    assert (
        configured_gemini.interactions.create
        .call_count == 2
    )


# ==========================================
# 5. Cross-merchant checkpoint isolation
# ==========================================

def test_checkpoint_merchant_isolation(
    configured_gemini,
    db_session,
    checkpoint_path,
):

    service = CheckpointGrowthAgent(
        checkpoint_path
    )

    started = service.start(
        db_session,
        "M002",
        "Analyze my payments.",
    )

    with pytest.raises(
        LookupError,
        match="Execution not found",
    ):

        service.inspect_run(
            db_session,
            "M001",
            started["run_id"],
        )

    with pytest.raises(
        LookupError,
        match="Execution not found",
    ):

        service.resume(
            db_session,
            "M001",
            started["run_id"],
        )

    assert (
        configured_gemini.interactions.create
        .call_count == 1
    )


# ==========================================
# 6. Unknown execution ID
# ==========================================

def test_unknown_execution(
    mock_gemini,
    db_session,
    checkpoint_path,
):

    service = CheckpointGrowthAgent(
        checkpoint_path
    )

    with pytest.raises(
        LookupError,
        match="Execution not found",
    ):

        service.inspect_run(
            db_session,
            "M001",
            str(uuid4()),
        )

    (
        mock_gemini.interactions.create
        .assert_not_called()
    )


# ==========================================
# 7. Invalid execution ID
# ==========================================

def test_invalid_execution_id(
    mock_gemini,
    db_session,
    checkpoint_path,
):

    service = CheckpointGrowthAgent(
        checkpoint_path
    )

    with pytest.raises(
        ValueError,
        match="Invalid execution ID",
    ):

        service.inspect_run(
            db_session,
            "M001",
            "invalid-run-id",
        )


# ==========================================
# 8. Changed Gemini model
# ==========================================

def test_resume_requires_original_model(
    configured_gemini,
    db_session,
    checkpoint_path,
):

    service = CheckpointGrowthAgent(
        checkpoint_path
    )

    started = service.start(
        db_session,
        "M002",
        "Analyze my payments.",
    )

    new_service = CheckpointGrowthAgent(
        checkpoint_path
    )

    new_service.agent.model = (
        "different-gemini-model"
    )

    with pytest.raises(
        RuntimeError,
        match="Gemini model changed",
    ):

        new_service.resume(
            db_session,
            "M002",
            started["run_id"],
        )

    assert (
        configured_gemini.interactions.create
        .call_count == 1
    )


# ==========================================
# 9. Invalid question
# ==========================================

def test_checkpoint_invalid_question(
    mock_gemini,
    db_session,
    checkpoint_path,
):

    service = CheckpointGrowthAgent(
        checkpoint_path
    )

    with pytest.raises(
        ValueError,
        match="Question cannot be empty",
    ):

        service.start(
            db_session,
            "M001",
            "   ",
        )

    (
        mock_gemini.interactions.create
        .assert_not_called()
    )