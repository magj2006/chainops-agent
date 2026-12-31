from unittest.mock import Mock

import pytest
from pydantic import BaseModel, ConfigDict

from chainops_agent.tools.definitions import (
    GET_ETH_BALANCE_TOOL,
    ToolDefinition,
)
from chainops_agent.tools.policy import (
    PolicyReason,
    PolicyStatus,
    ToolPolicy,
    ToolPolicyGate,
    build_default_tool_policy_gate,
)


class EmptyInput(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
    )


def create_test_tool(
    name: str,
    is_read_only: bool,
) -> tuple[ToolDefinition, Mock]:
    executor = Mock(return_value=None)

    tool = ToolDefinition(
        name=name,
        description=f"Test tool: {name}",
        args_schema=EmptyInput,
        executor=executor,
        is_read_only=is_read_only,
    )

    return tool, executor


def test_default_policy_allows_registered_read_only_balance_tool():
    gate = build_default_tool_policy_gate()

    decision = gate.evaluate(
        GET_ETH_BALANCE_TOOL,
        tool_call_count=0,
    )

    assert decision.status is PolicyStatus.ALLOW
    assert decision.allowed is True
    assert decision.reason is PolicyReason.ALLOWED
    assert decision.next_tool_call_count == 1


def test_policy_denies_tool_not_in_allowlist():
    gate = build_default_tool_policy_gate()

    tool, executor = create_test_tool(
        name="get_token_balance",
        is_read_only=True,
    )

    decision = gate.evaluate(
        tool,
        tool_call_count=0,
    )

    assert decision.status is PolicyStatus.DENY
    assert decision.reason is PolicyReason.TOOL_NOT_ALLOWLISTED
    assert decision.next_tool_call_count == 0

    executor.assert_not_called()


def test_policy_denies_side_effecting_tool():
    tool, executor = create_test_tool(
        name="send_eth",
        is_read_only=False,
    )

    gate = ToolPolicyGate(
        policy=ToolPolicy(
            allowed_tools=frozenset({"send_eth"}),
            read_only_only=True,
            max_tool_calls=3,
        )
    )

    decision = gate.evaluate(
        tool,
        tool_call_count=0,
    )

    assert decision.status is PolicyStatus.DENY
    assert decision.reason is PolicyReason.READ_ONLY_REQUIRED
    assert decision.next_tool_call_count == 0

    executor.assert_not_called()


def test_policy_denies_when_tool_call_budget_is_exhausted():
    gate = build_default_tool_policy_gate()

    decision = gate.evaluate(
        GET_ETH_BALANCE_TOOL,
        tool_call_count=3,
    )

    assert decision.status is PolicyStatus.DENY
    assert decision.reason is PolicyReason.TOOL_CALL_LIMIT_EXCEEDED
    assert decision.next_tool_call_count == 3


@pytest.mark.parametrize(
    ("tool_call_count", "expected_status", "expected_count"),
    [
        (0, PolicyStatus.ALLOW, 1),
        (1, PolicyStatus.ALLOW, 2),
        (2, PolicyStatus.ALLOW, 3),
        (3, PolicyStatus.DENY, 3),
    ],
)
def test_policy_call_budget_boundary(
    tool_call_count,
    expected_status,
    expected_count,
):
    gate = build_default_tool_policy_gate()

    decision = gate.evaluate(
        GET_ETH_BALANCE_TOOL,
        tool_call_count=tool_call_count,
    )

    assert decision.status is expected_status
    assert decision.next_tool_call_count == expected_count


@pytest.mark.parametrize(
    "tool_call_count",
    [
        -1,
        True,
        False,
        1.5,
        "1",
        None,
    ],
)
def test_policy_rejects_invalid_tool_call_count(tool_call_count):
    gate = build_default_tool_policy_gate()

    decision = gate.evaluate(
        GET_ETH_BALANCE_TOOL,
        tool_call_count=tool_call_count,
    )

    assert decision.status is PolicyStatus.DENY
    assert decision.reason is PolicyReason.INVALID_TOOL_CALL_COUNT
    assert decision.next_tool_call_count is None


@pytest.mark.parametrize(
    "max_tool_calls",
    [
        0,
        -1,
        True,
        1.5,
    ],
)
def test_policy_rejects_invalid_tool_call_limit(max_tool_calls):
    with pytest.raises(ValueError):
        ToolPolicy(max_tool_calls=max_tool_calls)


def test_policy_copies_allowlist_to_immutable_frozenset():
    allowed_tools = {"get_eth_balance"}

    policy = ToolPolicy(allowed_tools=allowed_tools)

    allowed_tools.add("send_eth")

    assert policy.allowed_tools == frozenset({"get_eth_balance"})


def test_policy_decision_is_immutable():
    gate = build_default_tool_policy_gate()

    decision = gate.evaluate(
        GET_ETH_BALANCE_TOOL,
        tool_call_count=0,
    )

    with pytest.raises(AttributeError):
        decision.status = PolicyStatus.DENY
