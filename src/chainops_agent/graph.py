from langgraph.graph import END, START, StateGraph
from langgraph.types import RetryPolicy

from .errors import RpcUnavailableError
from .nodes import (
    check_balance_node,
    eligible_node,
    get_balance_node,
    insufficient_node,
)
from .routing import route_after_balance_check
from .state import AgentState

builder = StateGraph(AgentState)

# Register nodes
builder.add_node(
    "get_balance",
    get_balance_node,
    retry_policy=RetryPolicy(
        max_attempts=3,
        initial_interval=0.2,
        backoff_factor=2.0,
        max_interval=1.0,
        jitter=False,
        retry_on=RpcUnavailableError,
    ),
)
builder.add_node("check_balance", check_balance_node)
builder.add_node("eligible_node", eligible_node)
builder.add_node("insufficient_node", insufficient_node)

# Fixed edges
builder.add_edge(START, "get_balance")
builder.add_edge("get_balance", "check_balance")

# Conditional edge
builder.add_conditional_edges(
    "check_balance",
    route_after_balance_check,
    {
        "eligible": "eligible_node",
        "insufficient": "insufficient_node",
    },
)

# Both branches terminate
builder.add_edge("eligible_node", END)
builder.add_edge("insufficient_node", END)

graph = builder.compile()
