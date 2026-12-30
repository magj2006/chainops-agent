from dataclasses import dataclass
from decimal import Decimal

from chainops_agent.intent import AgentIntent
from chainops_agent.intent_extractor import (
    DeterministicIntentExtractor,
    IntentExtractor,
)

from .errors import (
    IntentExtractionError,
    InvalidAddressError,
    RpcUnavailableError,
)
from .graph import graph
from .state import AgentState

WEI_PER_ETH = 10**18


@dataclass(frozen=True)
class AgentExecutionResult:
    ok: bool
    state: AgentState | None = None
    error_code: str | None = None
    message: str | None = None


def run_balance_check(
    address: str,
    threshold_wei: int,
) -> AgentExecutionResult:
    try:
        result = graph.invoke(
            {
                "address": address,
                "threshold_wei": threshold_wei,
            }
        )

        return AgentExecutionResult(
            ok=True,
            state=result,
            message="Balance check completed successfully.",
        )

    except InvalidAddressError:
        return AgentExecutionResult(
            ok=False,
            error_code="INVALID_ADDRESS",
            message="The provided Ethereum address is invalid.",
        )

    except RpcUnavailableError:
        return AgentExecutionResult(
            ok=False,
            error_code="RPC_UNAVAILABLE",
            message=("Blockchain RPC is currently unavailable. Please retry later."),
        )


def run_intent(intent: AgentIntent) -> AgentExecutionResult:
    """Execute a validated intent through the existing application layer."""

    if intent.needs_clarification or intent.address is None:
        return AgentExecutionResult(
            ok=False,
            error_code="NEEDS_CLARIFICATION",
            message="Please provide a valid Ethereum wallet address.",
        )

    if intent.intent != "get_eth_balance":
        return AgentExecutionResult(
            ok=False,
            error_code="UNSUPPORTED_INTENT",
            message=f"Unsupported intent: {intent.intent}",
        )

    # Convert ETH decimal string to integer Wei.
    # Decimal avoids floating-point precision errors.
    threshold_wei = int(Decimal(intent.threshold_eth) * WEI_PER_ETH)

    return run_balance_check(
        address=intent.address,
        threshold_wei=threshold_wei,
    )


def handle_user_request(
    text: str,
    extractor: IntentExtractor | None = None,
) -> AgentExecutionResult:
    """Extract an intent and execute it through the application layer."""

    active_extractor = (
        extractor if extractor is not None else DeterministicIntentExtractor()
    )

    try:
        intent = active_extractor.extract(text)

    except IntentExtractionError as exc:
        return AgentExecutionResult(
            ok=False,
            error_code=exc.error_code,
            message=exc.user_message,
        )

    return run_intent(intent)
