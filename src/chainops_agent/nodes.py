import logging

from .state import AgentState
from .tools.evm import get_eth_balance

logger = logging.getLogger(__name__)


def get_balance_node(state: AgentState) -> AgentState:
    address = state["address"]

    logger.debug(
        "Starting ETH balance lookup: address=%s",
        address,
    )

    balance_wei = get_eth_balance(address)

    logger.debug(
        "ETH balance lookup completed: balance_wei=%s",
        balance_wei,
    )

    return {
        "balance_wei": balance_wei,
    }


def check_balance_node(state: AgentState) -> AgentState:
    balance_wei = state["balance_wei"]
    threshold_wei = state["threshold_wei"]

    eligible = balance_wei >= threshold_wei

    logger.debug(
        "Balance check: balance_wei=%s threshold_wei=%s eligible=%s",
        balance_wei,
        threshold_wei,
        eligible,
    )

    return {
        "eligible": eligible,
    }


def eligible_node(state: AgentState) -> AgentState:
    logger.debug("Executing eligible branch")

    return {
        "message": (
            "Balance check passed. "
            "The wallet meets the required balance threshold."
        ),
    }


def insufficient_node(state: AgentState) -> AgentState:
    logger.debug("Executing insufficient branch")

    return {
        "message": (
            "Balance check failed. "
            "The wallet does not meet the required balance threshold."
        ),
    }