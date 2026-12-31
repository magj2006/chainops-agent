import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass

from pydantic import BaseModel, ConfigDict, Field, field_validator
from web3 import Web3

from . import evm

_TOOL_NAME_PATTERN = re.compile(r"^[a-z][a-z0-9_]{0,63}$")
_ADDRESS_PATTERN = r"^0x[a-fA-F0-9]{40}$"


@dataclass(frozen=True)
class ToolDefinition[ArgsT: BaseModel, ResultT]:
    """
    Immutable definition of one executable agent tool.

    The model provides metadata and an argument-validation contract.
    It does not decide whether a tool is authorized to execute.
    """

    name: str
    description: str
    args_schema: type[ArgsT]
    executor: Callable[[ArgsT], ResultT]
    is_read_only: bool

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not _TOOL_NAME_PATTERN.fullmatch(
            self.name
        ):
            raise ValueError(
                "Tool name must contain lowercase letters, numbers "
                "and underscores, and start with a lowercase letter."
            )

        if not isinstance(self.description, str) or not self.description.strip():
            raise ValueError("Tool description must not be empty.")

        if not isinstance(self.args_schema, type) or not issubclass(
            self.args_schema, BaseModel
        ):
            raise TypeError("args_schema must be a Pydantic BaseModel class.")

        if not callable(self.executor):
            raise TypeError("executor must be callable.")

        if not isinstance(self.is_read_only, bool):
            raise TypeError("is_read_only must be a boolean.")

    def validate_arguments(
        self,
        arguments: Mapping[str, object],
    ) -> ArgsT:
        """Validate untrusted arguments without executing the tool."""

        if not isinstance(arguments, Mapping):
            raise TypeError("Tool arguments must be a mapping.")

        return self.args_schema.model_validate(dict(arguments))


    def execute_validated(self, arguments: ArgsT) -> ResultT:
        """Execute arguments that have already passed schema validation."""

        if not isinstance(arguments, self.args_schema):
            raise TypeError(
                f"Expected validated arguments of type "
                f"{self.args_schema.__name__}."
            )

        return self.executor(arguments)


    def invoke(self, arguments: Mapping[str, object]) -> ResultT:
        """Validate arguments and execute the tool."""

        validated_arguments = self.validate_arguments(arguments)

        return self.execute_validated(validated_arguments)


class GetEthBalanceInput(BaseModel):
    """Validated arguments for the get_eth_balance tool."""

    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        frozen=True,
    )

    address: str = Field(
        description="Ethereum wallet address to query.",
        min_length=42,
        max_length=42,
        pattern=_ADDRESS_PATTERN,
    )

    @field_validator("address")
    @classmethod
    def validate_ethereum_address(cls, value: str) -> str:
        if not Web3.is_address(value):
            raise ValueError("Invalid Ethereum address.")

        return value


def _execute_get_eth_balance(arguments: GetEthBalanceInput) -> int:
    """Execute the existing EVM balance query and return Wei."""

    return evm.get_eth_balance(arguments.address)


GET_ETH_BALANCE_TOOL = ToolDefinition(
    name="get_eth_balance",
    description=(
        "Read the native ETH balance of an Ethereum address. "
        "Returns the balance as an integer number of Wei. "
        "This tool does not sign or submit transactions."
    ),
    args_schema=GetEthBalanceInput,
    executor=_execute_get_eth_balance,
    is_read_only=True,
)