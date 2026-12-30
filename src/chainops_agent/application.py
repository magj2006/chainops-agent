from dataclasses import dataclass

from .errors import InvalidAddressError, RpcUnavailableError
from .graph import graph
from .state import AgentState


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
            message=(
                "Blockchain RPC is currently unavailable. "
                "Please retry later."
            ),
        )