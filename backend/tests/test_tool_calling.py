import json
import pytest

from types import SimpleNamespace
from unittest.mock import MagicMock

from backend.app.agents.tool_calling import (
    ToolCallingAgent,
    get_gemini_tools,
    MAX_TOOL_CALLS,
)

from backend.app.agents.tools import (
    MerchantTools,
)

from backend.tests.test_gemini_client import (
    mock_gemini,
)

from backend.tests.test_agent_tools import (
    db_session,
)


# ==========================================
# Mock response helpers
# ==========================================

def make_step(**data):

    return SimpleNamespace(
        **data,
        model_dump=lambda: data.copy(),
    )


def make_response(
    steps=None,
    text=None,
    tokens=50,
):

    return SimpleNamespace(
        status="completed",
        steps=steps or [],
        output_text=text,
        usage=SimpleNamespace(
            total_tokens=tokens,
        ),
    )


def make_function_call(
    name="get_payment_summary",
    arguments=None,
    call_id="call_001",
):

    return make_step(
        type="function_call",
        name=name,
        arguments=(
            {} if arguments is None
            else arguments
        ),
        id=call_id,
    )


# ==========================================
# Tool schema tests
# ==========================================

def test_gemini_tool_definitions():

    tools = get_gemini_tools()

    assert len(tools) == 4

    assert all(
        tool["type"] == "function"
        for tool in tools
    )

    names = {
        tool["name"]
        for tool in tools
    }

    assert "get_payment_summary" in names
    assert "get_campaign_intelligence" in names


# ==========================================
# Real database + mocked LLM integration
# ==========================================

def test_payment_tool_execution(
    mock_gemini,
    db_session,
):

    thought_step = make_step(
        type="thought",
        signature="synthetic-test-signature",
    )

    first = make_response(
        steps=[
            thought_step,
            make_function_call(),
        ],
        tokens=100,
    )

    final = make_response(
        text="Net collections are Rs. 16,300.",
        tokens=80,
    )

    (
        mock_gemini.interactions.create
        .side_effect
    ) = [first, final]

    merchant_tools = MerchantTools(
        db_session,
        "M002",
    )

    agent = ToolCallingAgent()

    result = agent.run(
        "What are my net collections?",
        merchant_tools,
    )

    assert result["llm_requests"] == 2
    assert result["total_tokens"] == 180

    assert len(result["tool_calls"]) == 1

    trace = result["tool_calls"][0]

    assert trace["tool"] == "get_payment_summary"

    assert (
        trace["result"]["net_collections_paise"]
        == 1630000
    )

    second_request = (
        mock_gemini.interactions.create
        .call_args_list[1].kwargs
    )

    history = second_request["input"]

    assert any(
        step.get("signature")
        == "synthetic-test-signature"
        for step in history
    )

    function_result = next(
        step
        for step in history
        if step["type"] == "function_result"
    )

    assert (
        function_result["call_id"]
        == "call_001"
    )

    returned_data = json.loads(
        function_result["result"][0]["text"]
    )

    assert (
        returned_data["net_collections_paise"]
        == 1630000
    )


# ==========================================
# Multiple tool requests
# ==========================================

def test_multiple_tool_calls(mock_gemini):

    (
        mock_gemini.interactions.create
        .side_effect
    ) = [
        make_response(
            steps=[
                make_function_call(
                    name="list_campaigns",
                    call_id="call_001",
                ),
                make_function_call(
                    name="get_payment_summary",
                    call_id="call_002",
                ),
            ]
        ),
        make_response(
            text="Business analysis complete."
        ),
    ]

    merchant_tools = MagicMock(
        spec=MerchantTools
    )

    merchant_tools.execute.side_effect = [
        {"campaigns": []},
        {"net_collections_paise": 100000},
    ]

    agent = ToolCallingAgent()

    result = agent.run(
        "Analyze my business.",
        merchant_tools,
    )

    assert len(result["tool_calls"]) == 2

    assert (
        merchant_tools.execute.call_count
        == 2
    )


# ==========================================
# Agent guardrail tests
# ==========================================

def test_no_tool_selected(mock_gemini):

    (
        mock_gemini.interactions.create
        .return_value
    ) = make_response(
        text="Some general financial advice."
    )

    agent = ToolCallingAgent()

    with pytest.raises(
        RuntimeError,
        match="did not request",
    ):

        agent.run(
            "Analyze my business.",
            MagicMock(spec=MerchantTools),
        )


def test_cross_merchant_tool_rejected(
    mock_gemini,
    db_session,
):

    (
        mock_gemini.interactions.create
        .return_value
    ) = make_response(
        steps=[
            make_function_call(
                name="get_campaign_intelligence",
                arguments={
                    "campaign_id": "C003",
                    "start_date": "2026-12-01",
                    "end_date": "2026-12-07",
                    "refund_as_of": "2026-12-08",
                },
            )
        ]
    )

    merchant_tools = MerchantTools(
        db_session,
        "M001",
    )

    agent = ToolCallingAgent()

    with pytest.raises(
        ValueError,
        match="were rejected",
    ):

        agent.run(
            "Show another merchant's campaign.",
            merchant_tools,
        )

    assert (
        mock_gemini.interactions.create
        .call_count == 1
    )


def test_tool_call_limit(mock_gemini):

    calls = [
        make_function_call(
            call_id=f"call_{i}",
        )
        for i in range(MAX_TOOL_CALLS + 1)
    ]

    (
        mock_gemini.interactions.create
        .return_value
    ) = make_response(
        steps=calls
    )

    merchant_tools = MagicMock(
        spec=MerchantTools
    )

    agent = ToolCallingAgent()

    with pytest.raises(
        RuntimeError,
        match="Too many",
    ):

        agent.run(
            "Analyze everything.",
            merchant_tools,
        )

    merchant_tools.execute.assert_not_called()


def test_additional_tool_round_blocked(
    mock_gemini,
):

    (
        mock_gemini.interactions.create
        .side_effect
    ) = [
        make_response(
            steps=[make_function_call()],
        ),
        make_response(
            steps=[
                make_function_call(
                    name="list_campaigns",
                    call_id="call_002",
                )
            ],
        ),
    ]

    merchant_tools = MagicMock(
        spec=MerchantTools
    )

    merchant_tools.execute.return_value = {
        "net_collections_paise": 100000,
    }

    agent = ToolCallingAgent()

    with pytest.raises(
        RuntimeError,
        match="another tool round",
    ):

        agent.run(
            "Analyze my business.",
            merchant_tools,
        )

    assert merchant_tools.execute.call_count == 1