from langchain_core.messages import AIMessage, HumanMessage
from langgraph.graph.message import add_messages

from chainops_agent.conversation_state import AgentConversationState


def test_conversation_state_contains_messages_and_tool_call_count():
    state: AgentConversationState = {
        "messages": [HumanMessage(content="What is my ETH balance?")],
        "tool_call_count": 0,
    }

    assert len(state["messages"]) == 1
    assert state["messages"][0].content == "What is my ETH balance?"
    assert state["tool_call_count"] == 0


def test_messages_reducer_appends_new_message():
    existing = [
        HumanMessage(content="What is my ETH balance?", id="user-1"),
    ]

    updated = add_messages(
        existing,
        [
            AIMessage(content="I will check it.", id="ai-1"),
        ],
    )

    assert len(updated) == 2
    assert updated[0].id == "user-1"
    assert updated[1].id == "ai-1"


def test_messages_reducer_updates_existing_message_by_id():
    existing = [
        AIMessage(content="draft response", id="ai-1"),
    ]

    updated = add_messages(
        existing,
        [
            AIMessage(content="final response", id="ai-1"),
        ],
    )

    assert len(updated) == 1
    assert updated[0].id == "ai-1"
    assert updated[0].content == "final response"
