from __future__ import annotations

import re
from typing import Protocol

from pydantic import ValidationError

from chainops_agent.intent import AgentIntent


class IntentExtractor(Protocol):
    """Extract a validated AgentIntent from natural language."""

    def extract(self, text: str) -> AgentIntent: ...


_ADDRESS_RE = re.compile(
    r"(?<![A-Za-z0-9_])"
    r"0x[a-fA-F0-9]{40}"
    r"(?![A-Za-z0-9_])"
)

_THRESHOLD_CUE_RE = re.compile(
    r"\b(?:threshold|minimum|min|at\s+least|above|over)\b",
    re.IGNORECASE,
)

_THRESHOLD_RE = re.compile(
    r"\b(?:threshold|minimum|min|at\s+least|above|over)\b\s*"
    r"(?:of\s*)?"
    r"([0-9]+(?:\.[0-9]+)?)"
    r"(?![0-9A-Za-z_.])",
    re.IGNORECASE,
)


class DeterministicIntentExtractor:
    """Temporary extractor used before introducing an LLM."""

    def _clarification_required(
        self,
        address: str | None = None,
    ) -> AgentIntent:
        return AgentIntent(
            intent="get_eth_balance",
            address=address,
            threshold_eth="0",
            needs_clarification=True,
        )

    def extract(self, text: str) -> AgentIntent:
        addresses = _ADDRESS_RE.findall(text)

        # Exactly one unambiguous Ethereum address is required.
        if len(addresses) != 1:
            return self._clarification_required()

        threshold_eth = "0"

        # An explicitly requested threshold must be parseable.
        if _THRESHOLD_CUE_RE.search(text):
            threshold_match = _THRESHOLD_RE.search(text)

            if threshold_match is None:
                return self._clarification_required(address=addresses[0])

            threshold_eth = threshold_match.group(1)

        try:
            return AgentIntent(
                intent="get_eth_balance",
                address=addresses[0],
                threshold_eth=threshold_eth,
                needs_clarification=False,
            )
        except ValidationError:
            return self._clarification_required(address=addresses[0])
