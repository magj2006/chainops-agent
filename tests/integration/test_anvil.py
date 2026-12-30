import pytest

from chainops_agent.graph import graph
from chainops_agent.tools.evm import get_eth_balance, w3

pytestmark = pytest.mark.integration


# Anvil 默认第一个开发账户
ANVIL_DEFAULT_ACCOUNT = (
    "0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266"
)

# Anvil 默认账户余额：10,000 ETH
EXPECTED_BALANCE_WEI = 10_000 * 10**18

# 本地 Anvil 的 Chain ID
ANVIL_CHAIN_ID = 31337


def test_anvil_connection() -> None:
    """Verify that web3.py connects to the local Anvil node."""

    assert w3.is_connected(), (
        "Cannot connect to Anvil. "
        "Please start Anvil with `anvil`."
    )

    assert w3.eth.chain_id == ANVIL_CHAIN_ID


def test_get_eth_balance_from_real_rpc() -> None:
    """Verify that the EVM balance is returned through web3.py."""

    balance_wei = get_eth_balance(ANVIL_DEFAULT_ACCOUNT)

    assert balance_wei == EXPECTED_BALANCE_WEI


def test_graph_with_real_anvil() -> None:
    """Verify the complete Graph-to-Anvil integration."""

    result = graph.invoke(
        {
            "address": ANVIL_DEFAULT_ACCOUNT,
            "threshold_wei": 5_000 * 10**18,
        }
    )

    assert result["balance_wei"] == EXPECTED_BALANCE_WEI
    assert result["eligible"] is True

    assert result["message"].startswith(
        "Balance check passed."
    )