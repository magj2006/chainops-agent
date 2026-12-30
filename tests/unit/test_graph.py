import pytest

from chainops_agent import nodes
from chainops_agent.errors import RpcUnavailableError
from chainops_agent.graph import graph

BALANCE_WEI = 10_000 * 10**18

TEST_ADDRESS = "0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266"


@pytest.mark.parametrize(
    ("threshold_wei", "expected_eligible"),
    [
        (BALANCE_WEI - 1, True),
        (BALANCE_WEI, True),
        (BALANCE_WEI + 1, False),
    ],
    ids=[
        "balance-above-threshold",
        "balance-equals-threshold",
        "balance-below-threshold",
    ],
)
def test_balance_check_routing(
    monkeypatch,
    threshold_wei: int,
    expected_eligible: bool,
) -> None:
    calls = []

    def fake_get_eth_balance(address: str) -> int:
        calls.append(address)
        return BALANCE_WEI

    monkeypatch.setattr(
        nodes,
        "get_eth_balance",
        fake_get_eth_balance,
    )

    result = graph.invoke(
        {
            "address": TEST_ADDRESS,
            "threshold_wei": threshold_wei,
        }
    )

    # Blockchain tool should be called exactly once.
    assert calls == [TEST_ADDRESS]

    # Verify business decision.
    assert result["eligible"] is expected_eligible

    # Verify the selected conditional branch.
    if expected_eligible:
        assert result["message"].startswith(
            "Balance check passed."
        )
    else:
        assert result["message"].startswith(
            "Balance check failed."
        )

def test_graph_retries_transient_rpc_error(monkeypatch) -> None:
    calls = []

    def flaky_get_eth_balance(address: str) -> int:
        calls.append(address)

        # Simulate two temporary RPC failures.
        if len(calls) < 3:
            raise RpcUnavailableError("Temporary RPC failure")

        # Third attempt succeeds.
        return BALANCE_WEI

    monkeypatch.setattr(
        nodes,
        "get_eth_balance",
        flaky_get_eth_balance,
    )

    result = graph.invoke(
        {
            "address": TEST_ADDRESS,
            "threshold_wei": BALANCE_WEI,
        }
    )

    assert len(calls) == 3
    assert result["balance_wei"] == BALANCE_WEI
    assert result["eligible"] is True

def test_graph_does_not_retry_value_error(monkeypatch) -> None:
    calls = []

    def invalid_address_error(address: str) -> int:
        calls.append(address)
        raise ValueError("Invalid Ethereum address")

    monkeypatch.setattr(
        nodes,
        "get_eth_balance",
        invalid_address_error,
    )

    with pytest.raises(
        ValueError,
        match="Invalid Ethereum address",
    ):
        graph.invoke(
            {
                "address": "invalid-address",
                "threshold_wei": 1,
            }
        )

    assert len(calls) == 1

def test_graph_raises_after_retry_exhaustion(monkeypatch):
    calls = []

    def always_fail(address: str) -> int:
        calls.append(address)
        raise RpcUnavailableError("RPC unavailable")

    monkeypatch.setattr(
        nodes,
        "get_eth_balance",
        always_fail,
    )

    with pytest.raises(RpcUnavailableError):
        graph.invoke(
            {
                "address": TEST_ADDRESS,
                "threshold_wei": 100,
            }
        )

    assert len(calls) == 3