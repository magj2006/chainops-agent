from langgraph.graph import MessagesState


class AgentConversationState(MessagesState, total=False):
    """
    Conversation state for the ChainOps Agent.

    MessagesState provides the messages channel with the add_messages reducer.

    tool_call_count records how many tool calls have been authorized for dispatch during the current agent run.

    The count is consumed before tool execution, so failed executions cannot repeatedly bypass the execution budget.
    """

    tool_call_count: int
