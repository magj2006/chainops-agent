from chainops_agent.intent_extractor import DeterministicIntentExtractor

ADDRESS = "0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266"


def test_extract_address_and_threshold():
    extractor = DeterministicIntentExtractor()

    result = extractor.extract(
        f"Check the ETH balance of {ADDRESS} with a threshold of 0.25 ETH."
    )

    assert result.intent == "get_eth_balance"
    assert result.address == ADDRESS
    assert result.threshold_eth == "0.25"
    assert result.needs_clarification is False


def test_extract_without_threshold_defaults_to_zero():
    extractor = DeterministicIntentExtractor()

    result = extractor.extract(f"What is the ETH balance of {ADDRESS}?")

    assert result.intent == "get_eth_balance"
    assert result.address == ADDRESS
    assert result.threshold_eth == "0"
    assert result.needs_clarification is False


def test_extract_missing_address_requires_clarification():
    extractor = DeterministicIntentExtractor()

    result = extractor.extract("What is my ETH balance?")

    assert result.needs_clarification is True


def test_extract_decimal_threshold():
    extractor = DeterministicIntentExtractor()

    result = extractor.extract(f"Check {ADDRESS}, minimum 1.25 ETH.")

    assert result.threshold_eth == "1.25"


def test_extract_rejects_overlong_address():
    extractor = DeterministicIntentExtractor()

    result = extractor.extract(f"Check the ETH balance of {ADDRESS}A")

    assert result.needs_clarification is True


def test_extract_multiple_addresses_requires_clarification():
    extractor = DeterministicIntentExtractor()

    another_address = "0x0000000000000000000000000000000000000001"

    result = extractor.extract(f"Check {ADDRESS} and {another_address}")

    assert result.needs_clarification is True


def test_extract_rejects_threshold_with_more_than_18_decimals():
    extractor = DeterministicIntentExtractor()

    result = extractor.extract(f"Check {ADDRESS}, minimum 0.1234567890123456789 ETH.")

    assert result.needs_clarification is True
    assert result.address == ADDRESS
