class RpcUnavailableError(Exception):
    """Raised when the blockchain RPC is temporarily unavailable."""


class InvalidAddressError(ValueError):
    """Raised when an Ethereum address is invalid."""
