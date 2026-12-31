from __future__ import annotations

import copy
import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType

import requests

from chainops_agent.errors import (
    OllamaToolCallingAPIError,
    OllamaToolCallingResponseError,
    OllamaToolCallingUnavailableError,
)
from chainops_agent.tools.registry import ToolRegistry

DEFAULT_MODEL = "qwen3.5:9b"
DEFAULT_BASE_URL = "http://localhost:11434"
DEFAULT_TIMEOUT = 120.0
DEFAULT_TEMPERATURE = 0.0


@dataclass(frozen=True, slots=True)
class ToolCallProposal:
    """Untrusted tool-call proposal returned by the model."""

    name: str
    arguments: Mapping[str, object]
    call_id: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("Tool call name must be a non-empty string.")

        if not isinstance(self.arguments, Mapping):
            raise TypeError("Tool call arguments must be a mapping.")

        if any(not isinstance(key, str) for key in self.arguments):
            raise TypeError("Tool argument keys must be strings.")

        if self.call_id is not None and (
            not isinstance(self.call_id, str) or not self.call_id
        ):
            raise ValueError("Tool call ID must be a non-empty string when provided.")

        copied_arguments = copy.deepcopy(dict(self.arguments))
        object.__setattr__(self, "arguments", MappingProxyType(copied_arguments))


@dataclass(frozen=True, slots=True)
class ToolCallingResponse:
    """Validated envelope for one Ollama assistant response."""

    content: str
    tool_calls: tuple[ToolCallProposal, ...]
    assistant_message: Mapping[str, object]

    def __post_init__(self) -> None:
        if not isinstance(self.content, str):
            raise TypeError("Assistant content must be a string.")

        if not isinstance(self.tool_calls, tuple) or any(
            not isinstance(call, ToolCallProposal) for call in self.tool_calls
        ):
            raise TypeError("tool_calls must be a tuple of ToolCallProposal objects.")

        if not isinstance(self.assistant_message, Mapping):
            raise TypeError("assistant_message must be a mapping.")

        copied_message = copy.deepcopy(dict(self.assistant_message))
        object.__setattr__(
            self,
            "assistant_message",
            MappingProxyType(copied_message),
        )


class OllamaToolCaller:
    """Call Ollama's native chat API and parse tool-call proposals only.

    This class never invokes a tool executor. Returned proposals are untrusted
    and must pass application-side schema validation and policy authorization.
    """

    def __init__(
        self,
        model: str = DEFAULT_MODEL,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float = DEFAULT_TIMEOUT,
        temperature: float = DEFAULT_TEMPERATURE,
        think: bool = False,
        session: requests.Session | None = None,
    ) -> None:
        if not isinstance(model, str) or not model.strip():
            raise ValueError("Model name cannot be empty.")

        if not isinstance(base_url, str) or not base_url.startswith(
            ("http://", "https://")
        ):
            raise ValueError("base_url must use HTTP or HTTPS.")

        if (
            isinstance(timeout, bool)
            or not isinstance(timeout, (int, float))
            or not math.isfinite(timeout)
            or timeout <= 0
        ):
            raise ValueError("timeout must be a positive finite number.")

        if (
            isinstance(temperature, bool)
            or not isinstance(temperature, (int, float))
            or not math.isfinite(temperature)
            or temperature < 0
        ):
            raise ValueError("temperature must be a non-negative finite number.")

        if type(think) is not bool:
            raise TypeError("think must be a boolean.")

        self.model = model
        self.chat_url = f"{base_url.rstrip('/')}/api/chat"
        self.timeout = float(timeout)
        self.temperature = float(temperature)
        self.think = think
        self.session = session if session is not None else requests.Session()

    @staticmethod
    def build_tool_declarations(
        registry: ToolRegistry,
    ) -> list[dict[str, object]]:
        """Build Ollama function declarations from explicitly registered tools."""

        if not isinstance(registry, ToolRegistry):
            raise TypeError("registry must be a ToolRegistry instance.")

        tools = registry.list_tools()
        if not tools:
            raise ValueError("At least one registered tool is required.")

        declarations: list[dict[str, object]] = []
        for tool in tools:
            declarations.append(
                {
                    "type": "function",
                    "function": {
                        "name": tool.name,
                        "description": tool.description,
                        "parameters": tool.args_schema.model_json_schema(
                            mode="validation"
                        ),
                    },
                }
            )

        return declarations

    @staticmethod
    def _normalize_messages(
        messages: Sequence[Mapping[str, object]],
    ) -> list[dict[str, object]]:
        if isinstance(messages, (str, bytes)) or not isinstance(messages, Sequence):
            raise TypeError("messages must be a sequence of message mappings.")

        if not messages:
            raise ValueError("At least one conversation message is required.")

        normalized: list[dict[str, object]] = []
        for index, message in enumerate(messages):
            if not isinstance(message, Mapping):
                raise TypeError(f"Message {index} must be a mapping.")

            role = message.get("role")
            if not isinstance(role, str) or role not in {
                "system",
                "user",
                "assistant",
                "tool",
            }:
                raise ValueError(f"Message {index} has an unsupported role.")

            if not isinstance(message.get("content"), str):
                raise TypeError(f"Message {index} content must be a string.")

            normalized.append(copy.deepcopy(dict(message)))

        return normalized

    def _request_message(
        self,
        messages: list[dict[str, object]],
        tools: list[dict[str, object]],
    ) -> Mapping[str, object]:
        payload = {
            "model": self.model,
            "messages": messages,
            "tools": tools,
            "stream": False,
            "think": self.think,
            "options": {"temperature": self.temperature},
        }

        try:
            response = self.session.post(
                self.chat_url,
                json=payload,
                timeout=self.timeout,
            )
        except requests.RequestException as exc:
            raise OllamaToolCallingUnavailableError(
                "Could not connect to the Ollama service."
            ) from exc

        try:
            response.raise_for_status()
        except requests.HTTPError as exc:
            raise OllamaToolCallingAPIError(
                f"Ollama returned HTTP {response.status_code}."
            ) from exc

        try:
            body = response.json()
        except ValueError as exc:
            raise OllamaToolCallingResponseError(
                "Ollama returned a non-JSON API response."
            ) from exc

        if not isinstance(body, dict):
            raise OllamaToolCallingResponseError(
                "Ollama response must be a JSON object."
            )

        message = body.get("message")
        if not isinstance(message, dict):
            raise OllamaToolCallingResponseError(
                "Ollama response does not contain a message object."
            )

        return message

    @staticmethod
    def _parse_message(message: Mapping[str, object]) -> ToolCallingResponse:
        if message.get("role") != "assistant":
            raise OllamaToolCallingResponseError(
                "Ollama tool-calling response role must be assistant."
            )

        content = message.get("content", "")
        if not isinstance(content, str):
            raise OllamaToolCallingResponseError(
                "Assistant message content must be a string."
            )

        raw_tool_calls = message.get("tool_calls", [])
        if raw_tool_calls is None:
            raw_tool_calls = []
        if not isinstance(raw_tool_calls, list):
            raise OllamaToolCallingResponseError("Assistant tool_calls must be a list.")

        parsed_calls: list[ToolCallProposal] = []
        for index, raw_call in enumerate(raw_tool_calls):
            if not isinstance(raw_call, dict):
                raise OllamaToolCallingResponseError(
                    f"Tool call {index} must be an object."
                )

            function = raw_call.get("function")
            if not isinstance(function, dict):
                raise OllamaToolCallingResponseError(
                    f"Tool call {index} does not contain a function object."
                )

            name = function.get("name")
            arguments = function.get("arguments")
            call_id = raw_call.get("id")

            if not isinstance(name, str) or not name.strip():
                raise OllamaToolCallingResponseError(
                    f"Tool call {index} has an invalid function name."
                )
            if not isinstance(arguments, dict):
                raise OllamaToolCallingResponseError(
                    f"Tool call {index} arguments must be a JSON object."
                )
            if call_id is not None and (not isinstance(call_id, str) or not call_id):
                raise OllamaToolCallingResponseError(
                    f"Tool call {index} has an invalid ID."
                )

            try:
                parsed_calls.append(
                    ToolCallProposal(
                        name=name,
                        arguments=arguments,
                        call_id=call_id,
                    )
                )
            except (TypeError, ValueError) as exc:
                raise OllamaToolCallingResponseError(
                    f"Tool call {index} is invalid."
                ) from exc

        if not content.strip() and not parsed_calls:
            raise OllamaToolCallingResponseError(
                "Assistant response contains neither text nor tool calls."
            )

        return ToolCallingResponse(
            content=content,
            tool_calls=tuple(parsed_calls),
            assistant_message=message,
        )

    def call(
        self,
        messages: Sequence[Mapping[str, object]],
        registry: ToolRegistry,
    ) -> ToolCallingResponse:
        """Request a model response using schemas from the supplied registry."""

        normalized_messages = self._normalize_messages(messages)
        declarations = self.build_tool_declarations(registry)
        raw_message = self._request_message(normalized_messages, declarations)
        return self._parse_message(raw_message)
