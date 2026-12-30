from typing import Literal

from .state import AgentState


def route_after_balance_check(
    state: AgentState,
) -> Literal["eligible", "insufficient"]:
    if state["eligible"]:
        return "eligible"

    return "insufficient"
