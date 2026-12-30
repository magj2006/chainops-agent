import argparse
import logging
import sys
from decimal import Decimal, InvalidOperation

from web3 import Web3

from .application import run_balance_check


def main() -> None:
    parser = argparse.ArgumentParser(
        description="ChainOps deterministic Web3 agent"
    )

    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable debug logging",
    )

    parser.add_argument(
        "--address",
        required=True,
        help="Ethereum address to inspect",
    )

    parser.add_argument(
        "--threshold-eth",
        default=100,
        help="Minimum ETH balance required",
    )

    args = parser.parse_args()

    logging.basicConfig(
        level=logging.WARNING,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    logging.getLogger("chainops_agent").setLevel(
        logging.DEBUG if args.verbose else logging.WARNING
    )

    try:
        threshold_eth = Decimal(args.threshold_eth)

        if not threshold_eth.is_finite() or threshold_eth < 0:
            raise ValueError("Threshold must be a non-negative finite number.")

        threshold_wei = Web3.to_wei(threshold_eth, "ether")

    except (InvalidOperation, ValueError) as exc:
        parser.error(f"Invalid threshold: {exc}")

    execution = run_balance_check(
        address=args.address,
        threshold_wei=threshold_wei,
    )

    if not execution.ok:
        print(
            f"Error [{execution.error_code}]: {execution.message}",
            file=sys.stderr,
        )
        raise SystemExit(1)

    if execution.state is None:
        raise RuntimeError("Successful execution returned no state.")

    result = execution.state

    balance_wei = result["balance_wei"]
    balance_eth = Web3.from_wei(balance_wei, "ether")

    print("=== ChainOps Agent ===")
    print(f"Address:     {result['address']}")
    print(f"Balance:     {balance_eth} ETH")
    print(f"Balance Wei: {balance_wei}")
    print(f"Threshold:   {threshold_eth} ETH")
    print(f"Eligible:    {result['eligible']}")
    print(f"Message:       {result['message']}")
