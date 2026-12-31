from collections.abc import Iterable, Mapping
from typing import Any

from chainops_agent.errors import DuplicateToolError, UnknownToolError

from .definitions import GET_ETH_BALANCE_TOOL, ToolDefinition


class ToolRegistry:
    """
    Explicit registry of tools available to the ChainOps Agent.

    Only registered tools can be retrieved or invoked.
    """

    def __init__(
        self,
        tools: Iterable[ToolDefinition[Any, Any]] = (),
    ) -> None:
        self._tools: dict[str, ToolDefinition[Any, Any]] = {}

        for tool in tools:
            self.register(tool)

    def register(self, tool: ToolDefinition[Any, Any]) -> None:
        """Register a tool. Duplicate names are rejected."""

        if tool.name in self._tools:
            raise DuplicateToolError(f"Tool is already registered: {tool.name}")

        self._tools[tool.name] = tool

    def get(self, name: str) -> ToolDefinition[Any, Any]:
        """Return a registered tool by name."""

        try:
            return self._tools[name]
        except KeyError as exc:
            raise UnknownToolError(f"Tool is not registered: {name}") from exc

    def list_names(self) -> tuple[str, ...]:
        """Return registered tool names in registration order."""

        return tuple(self._tools)

    def list_tools(self) -> tuple[ToolDefinition[Any, Any], ...]:
        """Return an immutable snapshot of registered definitions."""

        return tuple(self._tools.values())

    def invoke(
        self,
        name: str,
        arguments: Mapping[str, object],
    ) -> Any:
        """
        Invoke an explicitly registered tool.

        ToolDefinition performs argument validation before execution.
        """

        tool = self.get(name)

        return tool.invoke(arguments)


def build_default_tool_registry() -> ToolRegistry:
    """Build the default registry with explicitly approved definitions."""

    return ToolRegistry(
        tools=[
            GET_ETH_BALANCE_TOOL,
        ]
    )
