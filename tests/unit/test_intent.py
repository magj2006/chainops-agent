import pytest
from pydantic import ValidationError

from chainops_agent.intent import AgentIntent

ADDRESS = "0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266"


def test_valid_intent():
    intent = AgentIntent(
        intent="get_eth_balance",
        address=ADDRESS,
        threshold_eth="0.25",
        needs_clarification=False,
    )

    assert intent.address == ADDRESS
    assert intent.threshold_eth == "0.25"


def test_address_can_be_none_when_clarification_required():
    intent = AgentIntent(
        intent="get_eth_balance",
        address=None,
        threshold_eth="0",
        needs_clarification=True,
    )

    assert intent.address is None
    assert intent.needs_clarification is True


def test_address_required_when_ready_to_execute():
    with pytest.raises(ValidationError):
        AgentIntent(
            intent="get_eth_balance",
            address=None,
            threshold_eth="0",
            needs_clarification=False,
        )


def test_rejects_threshold_with_more_than_18_decimals():
    with pytest.raises(ValidationError):
        AgentIntent(
            intent="get_eth_balance",
            address=ADDRESS,
            threshold_eth="0.1234567890123456789",
            needs_clarification=False,
        )


def test_intent_is_immutable():
    intent = AgentIntent(
        intent="get_eth_balance",
        address=ADDRESS,
        threshold_eth="0.25",
        needs_clarification=False,
    )

    with pytest.raises(ValidationError):
        intent.address = None
