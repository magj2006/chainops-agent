class RpcUnavailableError(Exception):
    """Raised when the blockchain RPC is temporarily unavailable."""


class InvalidAddressError(ValueError):
    """Raised when an Ethereum address is invalid."""


class IntentExtractionError(RuntimeError):
    """Base exception for intent extraction failures."""

    error_code = "INTENT_EXTRACTION_FAILED"
    user_message = "Unable to extract a valid intent from the request."


class OllamaUnavailableError(IntentExtractionError):
    """Raised when the local Ollama service cannot be reached."""

    error_code = "OLLAMA_UNAVAILABLE"
    user_message = "Ollama is unavailable. Please check the local service."


class OllamaAPIError(IntentExtractionError):
    """Raised when Ollama returns an HTTP error."""

    error_code = "OLLAMA_API_ERROR"
    user_message = "Ollama rejected the intent extraction request."


class OllamaResponseError(IntentExtractionError):
    """Raised when the Ollama API response has an invalid structure."""

    error_code = "OLLAMA_INVALID_RESPONSE"
    user_message = "Ollama returned an invalid API response."


class InvalidModelJSONError(IntentExtractionError):
    """Raised when the model content cannot be parsed as JSON."""

    error_code = "INVALID_MODEL_JSON"
    user_message = "The model did not return valid JSON."


class InvalidAgentIntentError(IntentExtractionError):
    """Raised when model JSON fails AgentIntent validation."""

    error_code = "INVALID_AGENT_INTENT"
    user_message = "The model output does not satisfy the AgentIntent schema."


class DuplicateToolError(ValueError):
    """Raised when a tool name is registered more than once."""


class UnknownToolError(LookupError):
    """Raised when a requested tool is not registered."""


class OllamaToolCallingError(RuntimeError):
    """Base exception for Ollama tool-calling failures."""

    error_code = "OLLAMA_TOOL_CALLING_FAILED"
    user_message = "Unable to obtain a valid tool-calling response from Ollama."


class OllamaToolCallingUnavailableError(OllamaToolCallingError):
    """Raised when the Ollama service cannot be reached for tool calling."""

    error_code = "OLLAMA_TOOL_CALLING_UNAVAILABLE"
    user_message = "Ollama is unavailable. Please check the local service."


class OllamaToolCallingAPIError(OllamaToolCallingError):
    """Raised when Ollama returns an HTTP/API error for tool calling."""

    error_code = "OLLAMA_TOOL_CALLING_API_ERROR"
    user_message = "Ollama rejected the tool-calling request."


class OllamaToolCallingResponseError(OllamaToolCallingError):
    """Raised when an Ollama tool-calling response is malformed."""

    error_code = "OLLAMA_TOOL_CALLING_INVALID_RESPONSE"
    user_message = "Ollama returned an invalid tool-calling response."
