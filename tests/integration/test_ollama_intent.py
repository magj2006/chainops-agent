import os

import pytest

from chainops_agent.application import handle_user_request
from chainops_agent.llm_intent_extractor import OllamaIntentExtractor

ADDRESS = "0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266"

RUN_INTEGRATION = os.getenv("RUN_OLLAMA_INTEGRATION") == "1"

pytestmark = pytest.mark.skipif(
    not RUN_INTEGRATION,
    reason="Set RUN_OLLAMA_INTEGRATION=1 to run Ollama integration tests.",
)


def make_extractor():
    return OllamaIntentExtractor(
        model=os.getenv("CHAINOPS_OLLAMA_MODEL", "qwen3.5:9b"),
        base_url=os.getenv(
            "OLLAMA_BASE_URL",
            "http://localhost:11434",
        ),
    )


def test_real_ollama_extracts_complete_intent():
    extractor = make_extractor()

    result = extractor.extract(
        f"查询钱包 {ADDRESS} 的原生 ETH 余额，判断余额是否达到 0.25 ETH。"
    )

    assert result.intent == "get_eth_balance"
    assert result.address == ADDRESS
    assert result.threshold_eth == "0.25"
    assert result.needs_clarification is False


def test_real_ollama_handles_missing_address():
    extractor = make_extractor()

    result = extractor.extract("查询我的 ETH 余额，判断是否超过 0.25 ETH。")

    assert result.address is None
    assert result.threshold_eth == "0.25"
    assert result.needs_clarification is True


def test_real_ollama_executes_existing_anvil_workflow():
    extractor = make_extractor()

    request = f"查询钱包 {ADDRESS} 的 ETH 余额，判断余额是否达到 0.25 ETH。"

    result = handle_user_request(
        request,
        extractor=extractor,
    )

    assert result.ok is True
    assert result.state is not None
    assert result.state["address"] == ADDRESS
    assert result.state["threshold_wei"] == 250000000000000000
    assert result.state["balance_wei"] == 10000000000000000000000
    assert result.state["eligible"] is True
