import json
from unittest.mock import create_autospec

import pytest
import requests

from chainops_agent.errors import (
    InvalidAgentIntentError,
    InvalidModelJSONError,
    OllamaAPIError,
    OllamaResponseError,
    OllamaUnavailableError,
)
from chainops_agent.intent import AgentIntent
from chainops_agent.llm_intent_extractor import OllamaIntentExtractor

ADDRESS = "0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266"


def make_response(content=None, response_body=None, status_code=200):
    """Create a real requests.Response for deterministic tests."""

    if response_body is None:
        response_body = {
            "message": {
                "role": "assistant",
                "content": content,
            }
        }

    response = requests.Response()
    response.status_code = status_code
    response.url = "http://localhost:11434/api/chat"
    response.encoding = "utf-8"
    response._content = json.dumps(response_body).encode("utf-8")

    return response


def make_session(*responses):
    """Create a Session mock constrained by the real Session API."""

    session = create_autospec(
        requests.Session,
        instance=True,
        spec_set=True,
    )

    session.post.side_effect = list(responses)

    return session


def valid_intent_json(
    address=ADDRESS,
    threshold_eth="0.25",
    needs_clarification=False,
):
    return json.dumps(
        {
            "intent": "get_eth_balance",
            "address": address,
            "threshold_eth": threshold_eth,
            "needs_clarification": needs_clarification,
        }
    )


def test_extract_valid_intent():
    session = make_session(make_response(valid_intent_json()))

    extractor = OllamaIntentExtractor(session=session)

    result = extractor.extract(f"查询 {ADDRESS} 的 ETH 余额，判断是否达到 0.25 ETH。")

    assert isinstance(result, AgentIntent)
    assert result.intent == "get_eth_balance"
    assert result.address == ADDRESS
    assert result.threshold_eth == "0.25"
    assert result.needs_clarification is False

    session.post.assert_called_once()

    payload = session.post.call_args.kwargs["json"]

    assert payload["model"] == "qwen3.5:9b"
    assert payload["stream"] is False
    assert payload["think"] is False
    assert payload["options"]["temperature"] == 0
    assert payload["format"] == AgentIntent.model_json_schema()


def test_extract_missing_address():
    session = make_session(
        make_response(
            valid_intent_json(
                address=None,
                threshold_eth="0.25",
                needs_clarification=True,
            )
        )
    )

    extractor = OllamaIntentExtractor(session=session)

    result = extractor.extract("查询我的 ETH 余额，判断是否达到 0.25 ETH。")

    assert result.address is None
    assert result.threshold_eth == "0.25"
    assert result.needs_clarification is True


def test_invalid_json_triggers_repair():
    session = make_session(
        make_response("this is not json"),
        make_response(valid_intent_json()),
    )

    extractor = OllamaIntentExtractor(session=session)

    result = extractor.extract(f"Check {ADDRESS}, minimum 0.25 ETH.")

    assert result.address == ADDRESS
    assert session.post.call_count == 2


def test_invalid_pydantic_output_triggers_repair():
    invalid_output = valid_intent_json(
        address=None,
        threshold_eth="0.25",
        needs_clarification=False,
    )

    session = make_session(
        make_response(invalid_output),
        make_response(
            valid_intent_json(
                address=None,
                threshold_eth="0.25",
                needs_clarification=True,
            )
        ),
    )

    extractor = OllamaIntentExtractor(session=session)

    result = extractor.extract("查询我的 ETH 余额，判断是否达到 0.25 ETH。")

    assert result.needs_clarification is True
    assert result.address is None
    assert session.post.call_count == 2


def test_invalid_json_after_retries_raises():
    session = make_session(
        make_response("invalid"),
        make_response("still invalid"),
    )

    extractor = OllamaIntentExtractor(session=session)

    with pytest.raises(InvalidModelJSONError):
        extractor.extract("Check my ETH balance.")

    assert session.post.call_count == 2


def test_invalid_agent_intent_after_retries_raises():
    invalid_output = valid_intent_json(
        address=None,
        needs_clarification=False,
    )

    session = make_session(
        make_response(invalid_output),
        make_response(invalid_output),
    )

    extractor = OllamaIntentExtractor(session=session)

    with pytest.raises(InvalidAgentIntentError):
        extractor.extract("Check my ETH balance.")

    assert session.post.call_count == 2


def test_ollama_connection_failure():
    session = make_session()
    session.post.side_effect = requests.ConnectionError("Connection refused")

    extractor = OllamaIntentExtractor(session=session)

    with pytest.raises(OllamaUnavailableError):
        extractor.extract("Check my ETH balance.")


def test_ollama_http_error():
    session = make_session(
        make_response(
            response_body={"error": "model not found"},
            status_code=404,
        )
    )

    extractor = OllamaIntentExtractor(session=session)

    with pytest.raises(OllamaAPIError):
        extractor.extract("Check my ETH balance.")


def test_invalid_ollama_response_shape():
    session = make_session(
        make_response(
            response_body={"unexpected": "response"},
        )
    )

    extractor = OllamaIntentExtractor(session=session)

    with pytest.raises(OllamaResponseError):
        extractor.extract("Check my ETH balance.")


def test_empty_request_does_not_call_ollama():
    session = make_session()

    extractor = OllamaIntentExtractor(session=session)

    result = extractor.extract("   ")

    assert result.needs_clarification is True
    assert result.address is None

    session.post.assert_not_called()
