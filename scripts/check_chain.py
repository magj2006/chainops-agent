from web3 import Web3

RPC_URL = "http://127.0.0.1:8545"

w3 = Web3(Web3.HTTPProvider(RPC_URL))


def main() -> None:
    print("Connected:", w3.is_connected())
    print("Chain ID:", w3.eth.chain_id)
    print("Block:", w3.eth.block_number)


if __name__ == "__main__":
    main()
