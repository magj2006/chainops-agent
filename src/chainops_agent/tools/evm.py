from requests.exceptions import ConnectionError as RequestsConnectionError
from requests.exceptions import Timeout as RequestsTimeout
from web3 import HTTPProvider, Web3

from ..errors import InvalidAddressError, RpcUnavailableError

RPC_URL = "http://127.0.0.1:8545"

provider = HTTPProvider(
    endpoint_uri=RPC_URL,
    request_kwargs={
        "timeout": 3,
    },
    exception_retry_configuration=None,
)

w3 = Web3(provider)


def get_eth_balance(address: str) -> int:
    # Validate input before making any network request.
    if not w3.is_address(address):
        raise InvalidAddressError(f"Invalid Ethereum address: {address}")

    checksum_address = w3.to_checksum_address(address)

    try:
        return w3.eth.get_balance(checksum_address)

    except (RequestsConnectionError, RequestsTimeout) as exc:
        raise RpcUnavailableError(
            f"RPC request failed: {RPC_URL}"
        ) from exc