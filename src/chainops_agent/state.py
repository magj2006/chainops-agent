from typing import TypedDict


class AgentState(TypedDict, total=False):
    # User Input
    address: str
    threshold_wei: int

    # Blockchain data
    balance_wei: int

    # Business decision
    eligible: bool

    # Final result
    message: str
