import pytest

from types import SimpleNamespace
from unittest.mock import MagicMock

from backend.app.agents.gemini_client import (
    GeminiClient,
    GeminiResponse,
    DEFAULT_MODEL,
)


# ==========================================
# Mock Gemini fixture
# ==========================================

@pytest.fixture
def mock_gemini(monkeypatch):

    monkeypatch.setenv(
        "GEMINI_API_KEY",
        "test-key-not-real",
    )

    monkeypatch.delenv(
        "GEMINI_MODEL",
        raising=False,
    )

    mock_client = MagicMock()

    monkeypatch.setattr(
        "backend.app.agents.gemini_client.genai.Client",
        MagicMock(return_value=mock_client),
    )

    return mock_client


# ==========================================
# Configuration tests
# ==========================================

def test_missing_api_key(monkeypatch):

    monkeypatch.delenv(
        "GEMINI_API_KEY",
        raising=False,
    )

    with pytest.raises(
        ValueError,
        match="GEMINI_API_KEY",
    ):
        GeminiClient()


def test_configurable_model(
    mock_gemini,
    monkeypatch,
):

    monkeypatch.setenv(
        "GEMINI_MODEL",
        "test-model",
    )

    client = GeminiClient()

    assert client.model == "test-model"


# ==========================================
# Input validation
# ==========================================

def test_empty_prompt(mock_gemini):

    client = GeminiClient()

    with pytest.raises(ValueError):
        client.generate_text("   ")

    (
        mock_gemini.interactions.create
        .assert_not_called()
    )


# ==========================================
# Successful generation
# ==========================================

def test_generate_text(mock_gemini):

    mock_response = SimpleNamespace(
        status="completed",
        output_text="Measure actual profitability.",
        usage=SimpleNamespace(
            total_input_tokens=10,
            total_output_tokens=8,
            total_thought_tokens=10,
            total_tokens=28,
        ),
    )

    (
        mock_gemini.interactions.create
        .return_value
    ) = mock_response

    client = GeminiClient()

    result = client.generate_text(
        "Explain profitability."
    )

    assert isinstance(
        result,
        GeminiResponse,
    )

    assert result.model == DEFAULT_MODEL

    assert (
        result.text
        == "Measure actual profitability."
    )

    assert result.input_tokens == 10
    assert result.output_tokens == 8
    assert result.thinking_tokens == 10
    assert result.total_tokens == 28

    assert result.to_dict()["total_tokens"] == 28

    (
        mock_gemini.interactions.create
        .assert_called_once_with(
            model=DEFAULT_MODEL,
            input="Explain profitability.",
            store=False,
            generation_config={
                "thinking_level": "low",
                "max_output_tokens": 1024,
            },
        )
    )


# ==========================================
# Invalid response handling
# ==========================================

def test_incomplete_response(mock_gemini):

    (
        mock_gemini.interactions.create
        .return_value
    ) = SimpleNamespace(
        status="incomplete",
        output_text="Partial response",
        usage=None,
    )

    client = GeminiClient()

    with pytest.raises(
        RuntimeError,
        match="did not complete",
    ):
        client.generate_text(
            "Explain profitability."
        )


def test_empty_response(mock_gemini):

    (
        mock_gemini.interactions.create
        .return_value
    ) = SimpleNamespace(
        status="completed",
        output_text="",
        usage=None,
    )

    client = GeminiClient()

    with pytest.raises(
        RuntimeError,
        match="empty response",
    ):
        client.generate_text("Hello")


def test_missing_usage_metadata(mock_gemini):

    (
        mock_gemini.interactions.create
        .return_value
    ) = SimpleNamespace(
        status="completed",
        output_text="Hello merchant.",
        usage=None,
    )

    client = GeminiClient()

    result = client.generate_text("Hello")

    assert result.input_tokens is None
    assert result.output_tokens is None
    assert result.thinking_tokens is None
    assert result.total_tokens is None