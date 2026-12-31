import re
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from .definitions import ToolDefinition

_TOOL_NAME_PATTERN = re.compile(r"^[a-z][a-z0-9_]{0,63}$")


class PolicyStatus(StrEnum):
    ALLOW = "ALLOW"
    DENY = "DENY"


class PolicyReason(StrEnum):
    ALLOWED = "ALLOWED"
    TOOL_NOT_ALLOWLISTED = "TOOL_NOT_ALLOWLISTED"
    READ_ONLY_REQUIRED = "READ_ONLY_REQUIRED"
    TOOL_CALL_LIMIT_EXCEEDED = "TOOL_CALL_LIMIT_EXCEEDED"
    INVALID_TOOL_CALL_COUNT = "INVALID_TOOL_CALL_COUNT"


@dataclass(frozen=True, slots=True)
class ToolPolicy:
    """Immutable execution policy for registered agent tools."""

    allowed_tools: frozenset[str] = frozenset({"get_eth_balance"})
    read_only_only: bool = True
    max_tool_calls: int = 3

    def __post_init__(self) -> None:
        if isinstance(self.allowed_tools, str):
            raise TypeError("allowed_tools must be a collection of tool names.")

        try:
            normalized_tools = frozenset(self.allowed_tools)
        except TypeError as exc:
            raise TypeError("allowed_tools must be an iterable of tool names.") from exc

        if any(
            not isinstance(name, str) or not _TOOL_NAME_PATTERN.fullmatch(name)
            for name in normalized_tools
        ):
            raise ValueError("allowed_tools contains an invalid tool name.")

        object.__setattr__(self, "allowed_tools", normalized_tools)

        if type(self.read_only_only) is not bool:
            raise TypeError("read_only_only must be a boolean.")

        if type(self.max_tool_calls) is not int or self.max_tool_calls <= 0:
            raise ValueError("max_tool_calls must be a positive integer.")


@dataclass(frozen=True, slots=True)
class ToolPolicyDecision:
    """Immutable result of a tool authorization decision."""

    status: PolicyStatus
    tool_name: str
    reason: PolicyReason
    message: str
    next_tool_call_count: int | None

    @property
    def allowed(self) -> bool:
        return self.status is PolicyStatus.ALLOW


@dataclass(frozen=True, slots=True)
class ToolPolicyGate:
    """Evaluate whether a registered tool is permitted to execute."""

    policy: ToolPolicy

    def __post_init__(self) -> None:
        if not isinstance(self.policy, ToolPolicy):
            raise TypeError("policy must be a ToolPolicy instance.")

    def evaluate(
        self,
        tool: ToolDefinition[Any, Any],
        tool_call_count: int,
    ) -> ToolPolicyDecision:
        """Return an authorization decision without executing the tool."""

        if not isinstance(tool, ToolDefinition):
            raise TypeError("tool must be a ToolDefinition instance.")

        if type(tool_call_count) is not int or tool_call_count < 0:
            return ToolPolicyDecision(
                status=PolicyStatus.DENY,
                tool_name=tool.name,
                reason=PolicyReason.INVALID_TOOL_CALL_COUNT,
                message="The tool call counter is invalid.",
                next_tool_call_count=None,
            )

        if tool.name not in self.policy.allowed_tools:
            return ToolPolicyDecision(
                status=PolicyStatus.DENY,
                tool_name=tool.name,
                reason=PolicyReason.TOOL_NOT_ALLOWLISTED,
                message="The requested tool is not allowlisted.",
                next_tool_call_count=tool_call_count,
            )

        if self.policy.read_only_only and not tool.is_read_only:
            return ToolPolicyDecision(
                status=PolicyStatus.DENY,
                tool_name=tool.name,
                reason=PolicyReason.READ_ONLY_REQUIRED,
                message="Only read-only tools are currently permitted.",
                next_tool_call_count=tool_call_count,
            )

        if tool_call_count >= self.policy.max_tool_calls:
            return ToolPolicyDecision(
                status=PolicyStatus.DENY,
                tool_name=tool.name,
                reason=PolicyReason.TOOL_CALL_LIMIT_EXCEEDED,
                message="The tool call budget has been exhausted.",
                next_tool_call_count=tool_call_count,
            )

        return ToolPolicyDecision(
            status=PolicyStatus.ALLOW,
            tool_name=tool.name,
            reason=PolicyReason.ALLOWED,
            message="The requested tool is allowed.",
            next_tool_call_count=tool_call_count + 1,
        )


def build_default_tool_policy_gate() -> ToolPolicyGate:
    """Build the default read-only policy for ChainOps Agent."""

    return ToolPolicyGate(
        policy=ToolPolicy(
            allowed_tools=frozenset({"get_eth_balance"}),
            read_only_only=True,
            max_tool_calls=3,
        )
    )
