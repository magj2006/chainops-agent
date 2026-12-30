import pytest

from chainops_agent import application
from chainops_agent.application import run_balance_check
from chainops_agent.errors import (
    InvalidAddressError,
    RpcUnavailableError,
)


class FakeGraph:
    def __init__(self, error: Exception):
        self.error = error
        self.calls = 0

    def invoke(self, state):
        self.calls += 1
        raise self.error


def test_application_handles_rpc_unavailable(monkeypatch):
    fake_graph = FakeGraph(
        RpcUnavailableError("RPC failed")
    )

    monkeypatch.setattr(
        application,
        "graph",
        fake_graph,
    )

    result = run_balance_check(
        address="0x1234",
        threshold_wei=100,
    )

    assert result.ok is False
    assert result.error_code == "RPC_UNAVAILABLE"
    assert result.state is None
    assert fake_graph.calls == 1


def test_application_handles_invalid_address(monkeypatch):
    fake_graph = FakeGraph(
        InvalidAddressError("Invalid address")
    )

    monkeypatch.setattr(
        application,
        "graph",
        fake_graph,
    )

    result = run_balance_check(
        address="invalid",
        threshold_wei=100,
    )

    assert result.ok is False
    assert result.error_code == "INVALID_ADDRESS"
    assert result.state is None
    assert fake_graph.calls == 1


def test_application_does_not_swallow_unexpected_errors(monkeypatch):
    fake_graph = FakeGraph(
        RuntimeError("Unexpected programming error")
    )

    monkeypatch.setattr(
        application,
        "graph",
        fake_graph,
    )

    with pytest.raises(
        RuntimeError,
        match="Unexpected programming error",
    ):
        run_balance_check(
            address="0x1234",
            threshold_wei=100,
        )