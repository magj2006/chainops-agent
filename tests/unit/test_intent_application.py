from unittest.mock import create_autospec

import pytest

from chainops_agent import application
from chainops_agent.application import AgentExecutionResult
from chainops_agent.errors import OllamaUnavailableError
from chainops_agent.intent import AgentIntent
from chainops_agent.intent_extractor import DeterministicIntentExtractor

ADDRESS = "0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266"


def mock_run_balance_check(monkeypatch, return_value):
    """Create an autospecced mock using the real function signature."""

    mock = create_autospec(
        application.run_balance_check,
        return_value=return_value,
    )

    monkeypatch.setattr(
        application,
        "run_balance_check",
        mock,
    )

    return mock


def test_run_intent_dispatches_to_balance_check(monkeypatch):
    """A valid intent should call the existing balance application."""

    expected = AgentExecutionResult(
        ok=True,
        message="Mock balance check completed.",
    )

    mock = mock_run_balance_check(
        monkeypatch,
        return_value=expected,
    )

    intent = AgentIntent(
        intent="get_eth_balance",
        address=ADDRESS,
        threshold_eth="0.25",
        needs_clarification=False,
    )

    result = application.run_intent(intent)

    assert result is expected

    mock.assert_called_once_with(
        address=ADDRESS,
        threshold_wei=250000000000000000,
    )


def test_run_intent_blocks_clarification(monkeypatch):
    """An incomplete intent must never reach the balance application."""

    expected = AgentExecutionResult(
        ok=True,
    )

    mock = mock_run_balance_check(
        monkeypatch,
        return_value=expected,
    )

    intent = AgentIntent(
        intent="get_eth_balance",
        address=None,
        threshold_eth="0",
        needs_clarification=True,
    )

    result = application.run_intent(intent)

    assert result.ok is False
    assert result.error_code == "NEEDS_CLARIFICATION"

    mock.assert_not_called()


def test_handle_user_request_end_to_end(monkeypatch):
    """Natural language should be extracted and dispatched correctly."""

    expected = AgentExecutionResult(
        ok=True,
        message="Mock execution completed.",
    )

    mock = mock_run_balance_check(
        monkeypatch,
        return_value=expected,
    )

    request = f"Check the ETH balance of {ADDRESS} with a threshold of 0.25 ETH."

    result = application.handle_user_request(request)

    assert result.ok is True

    mock.assert_called_once_with(
        address=ADDRESS,
        threshold_wei=250000000000000000,
    )


def test_handle_user_request_missing_address(monkeypatch):
    """A request without an address must not execute an RPC operation."""

    expected = AgentExecutionResult(
        ok=True,
    )

    mock = mock_run_balance_check(
        monkeypatch,
        return_value=expected,
    )

    result = application.handle_user_request("What is my ETH balance?")

    assert result.ok is False
    assert result.error_code == "NEEDS_CLARIFICATION"

    mock.assert_not_called()


def test_eth_to_wei_conversion_preserves_one_wei(monkeypatch):
    """The smallest ETH unit must convert to exactly one Wei."""

    expected = AgentExecutionResult(
        ok=True,
    )

    mock = mock_run_balance_check(
        monkeypatch,
        return_value=expected,
    )

    intent = AgentIntent(
        intent="get_eth_balance",
        address=ADDRESS,
        threshold_eth="0.000000000000000001",
        needs_clarification=False,
    )

    application.run_intent(intent)

    mock.assert_called_once_with(
        address=ADDRESS,
        threshold_wei=1,
    )


def test_handle_user_request_maps_ollama_unavailable(monkeypatch):
    """An Ollama outage should become a structured application error."""

    extractor = create_autospec(
        DeterministicIntentExtractor,
        instance=True,
        spec_set=True,
    )

    extractor.extract.side_effect = OllamaUnavailableError("Ollama connection refused.")

    result = application.handle_user_request(
        "Check my ETH balance.",
        extractor=extractor,
    )

    assert result.ok is False
    assert result.error_code == "OLLAMA_UNAVAILABLE"

    extractor.extract.assert_called_once_with("Check my ETH balance.")


def test_handle_user_request_does_not_swallow_unexpected_extractor_errors():
    """Unexpected programming errors must propagate."""

    class BrokenExtractor:
        def extract(self, text):
            raise RuntimeError("Unexpected extractor bug.")

    with pytest.raises(RuntimeError):
        application.handle_user_request(
            "Check my ETH balance.",
            extractor=BrokenExtractor(),
        )
