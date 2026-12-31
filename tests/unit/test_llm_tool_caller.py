import json
from unittest.mock import create_autospec

import pytest
import requests

from chainops_agent.errors import (
    OllamaToolCallingAPIError,
    OllamaToolCallingResponseError,
    OllamaToolCallingUnavailableError,
)
from chainops_agent.llm_tool_caller import (
    OllamaToolCaller,
    ToolCallProposal,
)
from chainops_agent.tools.definitions import (
    GET_ETH_BALANCE_TOOL,
    GetEthBalanceInput,
    ToolDefinition,
)
from chainops_agent.tools.registry import ToolRegistry, build_default_tool_registry

ADDRESS = "0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266"


def make_response(message=None, response_body=None, status_code=200):
    if response_body is None:
        response_body = {"message": message}

    response = requests.Response()
    response.status_code = status_code
    response.url = "http://localhost:11434/api/chat"
    response.encoding = "utf-8"
    response._content = json.dumps(response_body).encode("utf-8")
    return response


def make_session(*responses):
    session = create_autospec(
        requests.Session,
        instance=True,
        spec_set=True,
    )
    session.post.side_effect = list(responses)
    return session


def assistant_message(content="", tool_calls=None):
    message = {"role": "assistant", "content": content}
    if tool_calls is not None:
        message["tool_calls"] = tool_calls
    return message


def make_tool_call(name="get_eth_balance", arguments=None, call_id="call-1"):
    call = {
        "function": {
            "name": name,
            "arguments": arguments if arguments is not None else {"address": ADDRESS},
        }
    }
    if call_id is not None:
        call["id"] = call_id
    return call


def test_build_tool_declarations_from_registry_schema():
    declarations = OllamaToolCaller.build_tool_declarations(
        build_default_tool_registry()
    )

    assert declarations == [
        {
            "type": "function",
            "function": {
                "name": "get_eth_balance",
                "description": GET_ETH_BALANCE_TOOL.description,
                "parameters": GetEthBalanceInput.model_json_schema(mode="validation"),
            },
        }
    ]


def test_build_tool_declarations_rejects_empty_registry():
    with pytest.raises(ValueError, match="At least one"):
        OllamaToolCaller.build_tool_declarations(ToolRegistry())


def test_call_sends_registered_tools_to_ollama():
    session = make_session(
        make_response(assistant_message(content="I can check that balance."))
    )
    caller = OllamaToolCaller(session=session)
    registry = build_default_tool_registry()

    result = caller.call(
        [{"role": "user", "content": f"Check {ADDRESS}."}],
        registry,
    )

    assert result.content == "I can check that balance."
    assert result.tool_calls == ()

    payload = session.post.call_args.kwargs["json"]
    assert payload["model"] == "qwen3.5:9b"
    assert payload["stream"] is False
    assert payload["think"] is False
    assert payload["options"]["temperature"] == 0.0
    assert payload["tools"] == OllamaToolCaller.build_tool_declarations(registry)
    assert payload["messages"] == [{"role": "user", "content": f"Check {ADDRESS}."}]


def test_call_parses_one_tool_call_without_executing_it():
    executor = create_autospec(
        GET_ETH_BALANCE_TOOL.executor,
        return_value=123,
    )
    tool = ToolDefinition(
        name="get_eth_balance",
        description=GET_ETH_BALANCE_TOOL.description,
        args_schema=GetEthBalanceInput,
        executor=executor,
        is_read_only=True,
    )
    registry = ToolRegistry([tool])
    session = make_session(
        make_response(assistant_message(tool_calls=[make_tool_call()]))
    )

    result = OllamaToolCaller(session=session).call(
        [{"role": "user", "content": f"Check {ADDRESS}."}],
        registry,
    )

    assert result.content == ""
    assert len(result.tool_calls) == 1
    assert result.tool_calls[0] == ToolCallProposal(
        name="get_eth_balance",
        arguments={"address": ADDRESS},
        call_id="call-1",
    )
    executor.assert_not_called()


def test_call_parses_multiple_tool_calls_in_response_order():
    second_tool = ToolDefinition(
        name="get_token_balance",
        description="Read a token balance.",
        args_schema=GetEthBalanceInput,
        executor=lambda arguments: 0,
        is_read_only=True,
    )
    registry = ToolRegistry([GET_ETH_BALANCE_TOOL, second_tool])
    session = make_session(
        make_response(
            assistant_message(
                tool_calls=[
                    make_tool_call(),
                    make_tool_call(
                        name="get_token_balance",
                        arguments={"address": ADDRESS},
                        call_id="call-2",
                    ),
                ]
            )
        )
    )

    result = OllamaToolCaller(session=session).call(
        [{"role": "user", "content": "Check two balances."}],
        registry,
    )

    assert [call.name for call in result.tool_calls] == [
        "get_eth_balance",
        "get_token_balance",
    ]


def test_tool_call_arguments_are_copied_and_exposed_read_only():
    source_arguments = {"address": ADDRESS}
    proposal = ToolCallProposal(
        name="get_eth_balance",
        arguments=source_arguments,
    )

    source_arguments["address"] = "changed"

    assert proposal.arguments["address"] == ADDRESS
    with pytest.raises(TypeError):
        proposal.arguments["new_field"] = "not allowed"


def test_response_preserves_original_assistant_message():
    message = assistant_message(tool_calls=[make_tool_call()])
    session = make_session(make_response(message))

    result = OllamaToolCaller(session=session).call(
        [{"role": "user", "content": "Check balance."}],
        build_default_tool_registry(),
    )

    assert result.assistant_message["role"] == "assistant"
    assert result.assistant_message["tool_calls"] == message["tool_calls"]


@pytest.mark.parametrize(
    "message",
    [
        None,
        {"role": "user", "content": "wrong role"},
        {"role": "assistant", "content": 123},
        {"role": "assistant", "content": "", "tool_calls": "not-a-list"},
        {"role": "assistant", "content": "", "tool_calls": [{}]},
        {
            "role": "assistant",
            "content": "",
            "tool_calls": [{"function": {"name": "", "arguments": {}}}],
        },
        {
            "role": "assistant",
            "content": "",
            "tool_calls": [
                {
                    "function": {
                        "name": "get_eth_balance",
                        "arguments": "not-json",
                    }
                }
            ],
        },
        {"role": "assistant", "content": ""},
    ],
)
def test_call_rejects_malformed_assistant_message(message):
    session = make_session(make_response(response_body={"message": message}))

    with pytest.raises(OllamaToolCallingResponseError):
        OllamaToolCaller(session=session).call(
            [{"role": "user", "content": "Check balance."}],
            build_default_tool_registry(),
        )


def test_call_rejects_malformed_api_response():
    session = make_session(make_response(response_body={"unexpected": "shape"}))

    with pytest.raises(OllamaToolCallingResponseError):
        OllamaToolCaller(session=session).call(
            [{"role": "user", "content": "Check balance."}],
            build_default_tool_registry(),
        )


def test_call_rejects_non_json_api_response():
    response = requests.Response()
    response.status_code = 200
    response.url = "http://localhost:11434/api/chat"
    response._content = b"not-json"
    session = make_session(response)

    with pytest.raises(OllamaToolCallingResponseError):
        OllamaToolCaller(session=session).call(
            [{"role": "user", "content": "Check balance."}],
            build_default_tool_registry(),
        )


def test_call_maps_connection_failure():
    session = make_session()
    session.post.side_effect = requests.ConnectionError("Connection refused")

    with pytest.raises(OllamaToolCallingUnavailableError):
        OllamaToolCaller(session=session).call(
            [{"role": "user", "content": "Check balance."}],
            build_default_tool_registry(),
        )


def test_call_maps_http_error():
    session = make_session(
        make_response(
            response_body={"error": "model not found"},
            status_code=404,
        )
    )

    with pytest.raises(OllamaToolCallingAPIError):
        OllamaToolCaller(session=session).call(
            [{"role": "user", "content": "Check balance."}],
            build_default_tool_registry(),
        )


@pytest.mark.parametrize(
    "messages",
    [
        [],
        "not-a-list",
        [None],
        [{"role": "unknown", "content": "hello"}],
        [{"role": "user", "content": 123}],
    ],
)
def test_call_validates_input_messages(messages):
    caller = OllamaToolCaller(session=make_session())

    with pytest.raises((TypeError, ValueError)):
        caller.call(messages, build_default_tool_registry())


def test_call_requires_tool_registry_instance():
    caller = OllamaToolCaller(session=make_session())

    with pytest.raises(TypeError, match="ToolRegistry"):
        caller.call(
            [{"role": "user", "content": "Check balance."}],
            object(),
        )


def test_caller_validates_configuration():
    with pytest.raises(ValueError):
        OllamaToolCaller(model=" ")

    with pytest.raises(ValueError):
        OllamaToolCaller(base_url="file:///tmp/ollama")

    with pytest.raises(ValueError):
        OllamaToolCaller(timeout=0)

    with pytest.raises(ValueError):
        OllamaToolCaller(temperature=-1)

    with pytest.raises(TypeError):
        OllamaToolCaller(think=1)
