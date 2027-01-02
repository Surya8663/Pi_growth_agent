import pytest

from unittest.mock import MagicMock

from backend.app.agents.agent_runner import (
    GrowthAgent,
    MAX_LLM_REQUESTS,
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
# Multi-step business analysis
# ==========================================

def test_multi_step_campaign_analysis(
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
            text=(
                "C001 is profitable. "
                "C002 is loss-making."
            ),
            tokens=300,
        ),
    ]

    merchant_tools = MerchantTools(
        db_session,
        "M001",
    )

    agent = GrowthAgent()

    result = agent.run(
        "Compare my campaigns.",
        merchant_tools,
    )

    assert result["status"] == "completed"
    assert result["llm_requests"] == 3
    assert result["total_tool_calls"] == 3
    assert result["total_tokens"] == 600

    reports = {
        call["arguments"]["campaign_id"]:
        call["result"]["profitability"][
            "contribution_after_ads"
        ]
        for call in result["tool_calls"]
        if call["tool"]
        == "get_campaign_intelligence"
    }

    assert reports["C001"] == "10420.00"
    assert reports["C002"] == "-308.00"


# ==========================================
# Cache behavior
# ==========================================

def test_repeated_tool_uses_cache(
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
                )
            ],
        ),

        make_response(
            steps=[
                make_function_call(
                    call_id="call_002",
                )
            ],
        ),

        make_response(
            text="Payment analysis completed."
        ),
    ]

    merchant_tools = MagicMock(
        spec=MerchantTools
    )

    merchant_tools.execute.return_value = {
        "net_collections_paise": 100000
    }

    result = GrowthAgent().run(
        "Check my payments.",
        merchant_tools,
    )

    assert result["total_tool_calls"] == 2
    assert result["unique_tool_executions"] == 1
    assert result["cache_hits"] == 1

    merchant_tools.execute.assert_called_once()


# ==========================================
# Evidence validation
# ==========================================

def test_no_business_evidence(
    mock_gemini,
):

    (
        mock_gemini.interactions.create
        .return_value
    ) = make_response(
        text="Generic business advice."
    )

    with pytest.raises(
        RuntimeError,
        match="No business evidence",
    ):

        GrowthAgent().run(
            "Analyze my business.",
            MagicMock(spec=MerchantTools),
        )


# ==========================================
# Execution guardrails
# ==========================================

def test_per_round_tool_limit(
    mock_gemini,
):

    calls = [
        make_function_call(
            call_id=f"call_{i}"
        )
        for i in range(5)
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

    with pytest.raises(
        RuntimeError,
        match="Too many tool calls",
    ):

        GrowthAgent().run(
            "Analyze everything.",
            merchant_tools,
        )

    merchant_tools.execute.assert_not_called()


def test_total_tool_call_limit(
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

    merchant_tools = MagicMock(
        spec=MerchantTools
    )

    merchant_tools.execute.return_value = {
        "example": 100
    }

    with pytest.raises(
        RuntimeError,
        match="Total tool call limit",
    ):

        GrowthAgent().run(
            "Analyze everything.",
            merchant_tools,
        )


def test_llm_request_limit(
    mock_gemini,
):

    (
        mock_gemini.interactions.create
        .side_effect
    ) = [
        make_response(
            steps=[
                make_function_call(
                    call_id=f"call_{i}"
                )
            ]
        )
        for i in range(MAX_LLM_REQUESTS)
    ]

    merchant_tools = MagicMock(
        spec=MerchantTools
    )

    merchant_tools.execute.return_value = {
        "example": 100
    }

    with pytest.raises(
        RuntimeError,
        match="Maximum LLM request",
    ):

        GrowthAgent().run(
            "Keep analyzing.",
            merchant_tools,
        )

    assert (
        mock_gemini.interactions.create
        .call_count == MAX_LLM_REQUESTS
    )


# ==========================================
# Merchant isolation
# ==========================================

def test_unauthorized_campaign(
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
            )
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

        GrowthAgent().run(
            "Read another merchant's report.",
            merchant_tools,
        )


# ==========================================
# Input validation
# ==========================================

def test_invalid_prompt(mock_gemini):

    with pytest.raises(ValueError):

        GrowthAgent().run(
            "   ",
            MagicMock(spec=MerchantTools),
        )

    (
        mock_gemini.interactions.create
        .assert_not_called()
    )


# ==========================================
# Missing token information
# ==========================================

def test_missing_token_usage(
    mock_gemini,
):

    first = make_response(
        steps=[make_function_call()]
    )

    first.usage = None

    final = make_response(
        text="Analysis complete."
    )

    (
        mock_gemini.interactions.create
        .side_effect
    ) = [first, final]

    merchant_tools = MagicMock(
        spec=MerchantTools
    )

    merchant_tools.execute.return_value = {
        "net_collections_paise": 200000
    }

    result = GrowthAgent().run(
        "Analyze payments.",
        merchant_tools,
    )

    assert result["total_tokens"] is None