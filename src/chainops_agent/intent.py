from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

ADDRESS_PATTERN = r"^0x[a-fA-F0-9]{40}$"

THRESHOLD_ETH_PATTERN = r"^(?:0|[1-9][0-9]*)(?:\.[0-9]{1,18})?$"


class AgentIntent(BaseModel):
    """Structured intent extracted from a user's natural language request."""

    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        frozen=True,
        str_strip_whitespace=True,
    )

    intent: Literal["get_eth_balance"] = Field(
        description=(
            "The requested operation. Currently only ETH balance lookup is supported."
        ),
    )

    address: str | None = Field(
        description=(
            "Ethereum wallet address, exactly 42 characters "
            "including 0x prefix. Null when the address is "
            "missing or ambiguous and clarification is required."
        ),
        min_length=42,
        max_length=42,
        pattern=ADDRESS_PATTERN,
    )

    threshold_eth: str = Field(
        description=(
            "Non-negative ETH threshold as a decimal string. "
            "Must have at most 18 decimal places. "
            "Example: 5 or 0.25."
        ),
        pattern=THRESHOLD_ETH_PATTERN,
    )

    needs_clarification: bool = Field(
        description=("Whether the user's request requires further clarification."),
    )

    @model_validator(mode="after")
    def validate_address_requirement(self) -> Self:
        """A complete executable intent must contain an address."""

        if not self.needs_clarification and self.address is None:
            raise ValueError(
                "An Ethereum address is required when needs_clarification is False."
            )

        return self
