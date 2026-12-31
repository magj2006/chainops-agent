from langgraph.graph import MessagesState


class AgentConversationState(MessagesState, total=False):
    """
    Conversation state for the ChainOps Agent.

    MessagesState provides the messages channel with the add_messages reducer.

    tool_call_count records how many tool calls have been executed
    during the current agent run.
    """

    tool_call_count: int
