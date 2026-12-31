import pytest

from chainops_agent.tools.registry import build_default_tool_registry

pytestmark = pytest.mark.integration

ANVIL_DEFAULT_ACCOUNT = "0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266"

EXPECTED_BALANCE_WEI = 10_000 * 10**18


def test_tool_registry_executes_balance_query_against_anvil():
    registry = build_default_tool_registry()

    balance_wei = registry.invoke(
        "get_eth_balance",
        {"address": ANVIL_DEFAULT_ACCOUNT},
    )

    assert type(balance_wei) is int
    assert balance_wei == EXPECTED_BALANCE_WEI
