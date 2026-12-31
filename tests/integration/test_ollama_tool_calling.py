import os

import pytest

from chainops_agent.llm_tool_caller import OllamaToolCaller
from chainops_agent.tools.registry import build_default_tool_registry

ADDRESS = "0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266"

RUN_INTEGRATION = os.getenv("RUN_OLLAMA_INTEGRATION") == "1"

pytestmark = pytest.mark.skipif(
    not RUN_INTEGRATION,
    reason="Set RUN_OLLAMA_INTEGRATION=1 to run Ollama tool-calling integration tests.",
)


def test_real_qwen_requests_get_eth_balance_tool_call():
    caller = OllamaToolCaller(
        model=os.getenv("CHAINOPS_OLLAMA_MODEL", "qwen3.5:9b"),
        base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
        timeout=120,
        temperature=0,
        think=False,
    )

    result = caller.call(
        [
            {
                "role": "system",
                "content": (
                    "You are a tool-calling assistant. When the user asks for "
                    "an ETH balance, call the get_eth_balance tool. Do not "
                    "answer from memory and do not invent a result."
                ),
            },
            {
                "role": "user",
                "content": (
                    f"Use get_eth_balance to read the native ETH balance "
                    f"for this address: {ADDRESS}. Return a tool call only."
                ),
            },
        ],
        build_default_tool_registry(),
    )

    assert result.tool_calls, (
        "The model returned no tool call. Inspect the local model version and "
        "the raw Ollama response before changing the parser."
    )

    proposal = result.tool_calls[0]
    assert proposal.name == "get_eth_balance"
    assert proposal.arguments == {"address": ADDRESS}
