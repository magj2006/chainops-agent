from unittest.mock import create_autospec

import pytest
from pydantic import ValidationError

from chainops_agent import errors
from chainops_agent.tools import definitions
from chainops_agent.tools.definitions import (
    GET_ETH_BALANCE_TOOL,
    GetEthBalanceInput,
)
from chainops_agent.tools.registry import (
    ToolRegistry,
    build_default_tool_registry,
)

ADDRESS = "0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266"


def test_default_registry_contains_only_registered_tools():
    registry = build_default_tool_registry()

    assert registry.list_names() == ("get_eth_balance",)

    tool = registry.get("get_eth_balance")

    assert tool is GET_ETH_BALANCE_TOOL
    assert tool.is_read_only is True
    assert tool.args_schema is GetEthBalanceInput


def test_registry_rejects_duplicate_tool_registration():
    registry = ToolRegistry(
        tools=[GET_ETH_BALANCE_TOOL],
    )

    with pytest.raises(
        errors.DuplicateToolError,
        match="already registered",
    ):
        registry.register(GET_ETH_BALANCE_TOOL)


def test_registry_rejects_unknown_tool():
    registry = build_default_tool_registry()

    with pytest.raises(
        errors.UnknownToolError,
        match="not registered",
    ):
        registry.get("send_eth")


def test_registry_cannot_invoke_unknown_tool():
    registry = build_default_tool_registry()

    with pytest.raises(errors.UnknownToolError):
        registry.invoke(
            "send_eth",
            {"address": ADDRESS},
        )


def test_tool_invocation_validates_arguments_before_execution(monkeypatch):
    mock_balance = create_autospec(
        definitions.evm.get_eth_balance,
        return_value=123456789,
    )

    monkeypatch.setattr(
        definitions.evm,
        "get_eth_balance",
        mock_balance,
    )

    registry = build_default_tool_registry()

    result = registry.invoke(
        "get_eth_balance",
        {"address": ADDRESS},
    )

    assert result == 123456789

    mock_balance.assert_called_once_with(ADDRESS)


@pytest.mark.parametrize(
    "arguments",
    [
        {},
        {"address": "invalid-address"},
        {"address": "0x" + "g" * 40},
        {"address": ADDRESS, "private_key": "unexpected"},
        {"address": 12345},
    ],
    ids=[
        "missing-address",
        "invalid-address",
        "invalid-hex",
        "unexpected-field",
        "wrong-type",
    ],
)
def test_tool_rejects_invalid_arguments_before_execution(
    monkeypatch,
    arguments,
):
    mock_balance = create_autospec(
        definitions.evm.get_eth_balance,
        return_value=123456789,
    )

    monkeypatch.setattr(
        definitions.evm,
        "get_eth_balance",
        mock_balance,
    )

    registry = build_default_tool_registry()

    with pytest.raises(ValidationError):
        registry.invoke(
            "get_eth_balance",
            arguments,
        )

    mock_balance.assert_not_called()


def test_tool_input_is_immutable():
    arguments = GetEthBalanceInput(address=ADDRESS)

    with pytest.raises(ValidationError):
        arguments.address = "0x" + "1" * 40
