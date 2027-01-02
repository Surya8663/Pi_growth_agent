import pytest

from unittest.mock import MagicMock

from backend.app.agents.graph_agent import (
    GraphGrowthAgent,
)

from backend.app.agents.agent_runner import (
    MAX_LLM_REQUESTS,
)

from backend.app.agents.agent_evaluation import (
    evaluate_result,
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

from backend.tests.test_tool_calling import (
    make_response,
    make_function_call,
)


REPORT_ARGUMENTS = {
    "start_date": "2026-12-01",
    "end_date": "2026-12-07",
    "refund_as_of": "2026-12-08",
}


# ==========================================
# Graph construction
# ==========================================

def test_graph_structure(mock_gemini):

    agent = GraphGrowthAgent()

    graph = agent.build_graph(
        MagicMock(spec=MerchantTools)
    )

    nodes = graph.get_graph().nodes

    assert "llm" in nodes
    assert "tools" in nodes
    assert "finalize" in nodes


# ==========================================
# Multi-step graph execution
# ==========================================

def test_multi_step_graph_execution(
    mock_gemini,
    db_session,
):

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
            ],
            tokens=100,
        ),

        make_response(
            steps=[
                make_function_call(
                    name="get_campaign_intelligence",
                    arguments={
                        **REPORT_ARGUMENTS,
                        "campaign_id": "C001",
                    },
                    call_id="call_002",
                ),

                make_function_call(
                    name="get_campaign_intelligence",
                    arguments={
                        **REPORT_ARGUMENTS,
                        "campaign_id": "C002",
                    },
                    call_id="call_003",
                ),
            ],
            tokens=200,
        ),

        make_response(
            text="C001 has positive contribution. "
                 "C002 has negative contribution.",
            tokens=300,
        ),
    ]

    merchant_tools = MerchantTools(
        db_session,
        "M001",
    )

    result = GraphGrowthAgent().run(
        "Compare my campaigns.",
        merchant_tools,
    )

    assert result["status"] == "completed"
    assert result["llm_requests"] == 3
    assert result["total_tool_calls"] == 3
    assert result["total_tokens"] == 600

    evaluation = evaluate_result(
        result,
        "meera_campaigns",
    )

    assert evaluation["passed"] is True


# ==========================================
# Cache integration
# ==========================================

def test_graph_tool_cache(
    mock_gemini,
):

    (
        mock_gemini.interactions.create
        .side_effect
    ) = [
        make_response(
            steps=[
                make_function_call(
                    call_id="call_001",
                ),
            ],
        ),

        make_response(
            steps=[
                make_function_call(
                    call_id="call_002",
                ),
            ],
        ),

        make_response(
            text="Payment analysis completed."
        ),
    ]

    tools = MagicMock(
        spec=MerchantTools
    )

    tools.execute.return_value = {
        "net_collections_paise": 100000
    }

    result = GraphGrowthAgent().run(
        "Analyze payments.",
        tools,
    )

    assert result["cache_hits"] == 1
    assert result["unique_tool_executions"] == 1

    tools.execute.assert_called_once()


# ==========================================
# Evidence guardrail
# ==========================================

def test_graph_no_business_evidence(
    mock_gemini,
):

    (
        mock_gemini.interactions.create
        .return_value
    ) = make_response(
        text="Generic advice."
    )

    with pytest.raises(
        RuntimeError,
        match="No business evidence",
    ):

        GraphGrowthAgent().run(
            "Analyze my business.",
            MagicMock(spec=MerchantTools),
        )


# ==========================================
# Merchant isolation
# ==========================================

def test_graph_merchant_isolation(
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
                    **REPORT_ARGUMENTS,
                    "campaign_id": "C003",
                },
            ),
        ]
    )

    merchant_tools = MerchantTools(
        db_session,
        "M001",
    )

    with pytest.raises(
        ValueError,
        match="was rejected",
    ):

        GraphGrowthAgent().run(
            "Retrieve another merchant's campaign.",
            merchant_tools,
        )


# ==========================================
# Request limits
# ==========================================

def test_graph_llm_request_limit(
    mock_gemini,
):

    (
        mock_gemini.interactions.create
        .side_effect
    ) = [
        make_response(
            steps=[
                make_function_call(
                    call_id=f"call_{i}",
                ),
            ],
        )
        for i in range(MAX_LLM_REQUESTS)
    ]

    tools = MagicMock(
        spec=MerchantTools
    )

    tools.execute.return_value = {
        "example": 100
    }

    with pytest.raises(
        RuntimeError,
        match="Maximum LLM request",
    ):

        GraphGrowthAgent().run(
            "Keep analyzing.",
            tools,
        )

    assert (
        mock_gemini.interactions.create
        .call_count == MAX_LLM_REQUESTS
    )


def test_graph_per_round_limit(
    mock_gemini,
):

    (
        mock_gemini.interactions.create
        .return_value
    ) = make_response(
        steps=[
            make_function_call(
                call_id=f"call_{i}"
            )
            for i in range(5)
        ]
    )

    tools = MagicMock(
        spec=MerchantTools
    )

    with pytest.raises(
        RuntimeError,
        match="Too many tool calls",
    ):

        GraphGrowthAgent().run(
            "Analyze everything.",
            tools,
        )

    tools.execute.assert_not_called()


def test_graph_total_tool_limit(
    mock_gemini,
):

    (
        mock_gemini.interactions.create
        .side_effect
    ) = [

        make_response(
            steps=[
                make_function_call(
                    call_id=f"first_{i}"
                )
                for i in range(4)
            ]
        ),

        make_response(
            steps=[
                make_function_call(
                    call_id=f"second_{i}"
                )
                for i in range(4)
            ]
        ),

        make_response(
            steps=[
                make_function_call(
                    call_id="extra_call"
                )
            ]
        ),
    ]

    tools = MagicMock(
        spec=MerchantTools
    )

    tools.execute.return_value = {
        "example": 100
    }

    with pytest.raises(
        RuntimeError,
        match="Total tool call limit",
    ):

        GraphGrowthAgent().run(
            "Analyze everything.",
            tools,
        )


# ==========================================
# Input validation
# ==========================================

def test_graph_invalid_prompt(
    mock_gemini,
):

    with pytest.raises(ValueError):

        GraphGrowthAgent().run(
            "   ",
            MagicMock(spec=MerchantTools),
        )

    (
        mock_gemini.interactions.create
        .assert_not_called()
    )