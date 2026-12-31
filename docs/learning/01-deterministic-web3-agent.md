# 01 — Deterministic Web3 Agent

> Milestone: M1 — Deterministic Web3 Agent
> Status: Completed
> Project: ChainOps Agent
> Python: 3.12+
> Dependency manager: uv
> Agent orchestration: LangGraph
> Blockchain client: web3.py
> Local EVM: Foundry Anvil

## 1. Learning objectives

M1 establishes the deterministic foundation of ChainOps Agent without an LLM deciding what to do.

The milestone covers:

- LangGraph State, Node, Edge and Conditional Edge
- LangGraph RetryPolicy
- Python module boundaries and testing with monkeypatch
- Web3.py and Ethereum JSON-RPC
- Anvil for reproducible local EVM testing
- ETH / Wei precision handling
- structured application errors
- unit and integration testing

The resulting workflow is deliberately narrow: read native ETH balance, compare it with a threshold, and return an eligibility result.

## 2. Runtime behavior

Example:

```fish
uv run chainops-agent \
  --address 0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266 \
  --threshold-eth 5000
```

Expected Anvil result:

```text
Address:       0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266
Balance:       10000 ETH
Balance Wei:   10000000000000000000000
Threshold:     5000 ETH
Eligible:      True
```

`Eligible` only means the queried balance meets the supplied threshold. It is not a transaction-eligibility or risk assessment.

## 3. Execution architecture

```text
User / CLI
    ↓
Application Layer
    ↓
LangGraph
    ↓
get_balance_node
    ↓
EVM Tool
    ↓
web3.py
    ↓
HTTP JSON-RPC
    ↓
Anvil / EVM
    ↓
check_balance_node
    ↓
Conditional Routing
    ├── eligible_node
    └── insufficient_node
```

## 4. State contract

M1 uses a `TypedDict` state containing:

```python
class AgentState(TypedDict, total=False):
    address: str
    threshold_wei: int
    balance_wei: int
    eligible: bool
    message: str
```

Graph nodes return partial state updates. The graph merges those updates into the current state.

## 5. ETH / Wei precision

```text
1 ETH = 10^18 Wei
```

RPC balances are returned in Wei. User-facing decimal amounts are converted with `Decimal` and then stored and compared as integer Wei.

The M1 rule is:

```text
Do not use float for exact asset amounts.
```

This rule remains in force for M2 and M3.

## 6. Error contract

| Exception | Meaning | Application handling |
|---|---|---|
| `InvalidAddressError` | Address input is invalid | `INVALID_ADDRESS`; no retry |
| `RpcUnavailableError` | RPC connection or timeout failure | Retry at `get_balance`; then `RPC_UNAVAILABLE` |
| Unexpected exception | Programming/runtime error | Propagate for diagnosis |

Low-level transport errors are normalized at the EVM integration boundary rather than leaking into Graph and Application code.

## 7. RetryPolicy

The `get_balance` node owns RPC retries.

| Parameter | Value |
|---|---:|
| `max_attempts` | 3 |
| `initial_interval` | 0.2 s |
| `backoff_factor` | 2.0 |
| `max_interval` | 1.0 s |
| `jitter` | False |
| `retry_on` | `RpcUnavailableError` |

The first execution counts as an attempt. Therefore `max_attempts=3` means one initial attempt plus at most two retries.

Web3.py provider-level exception retries are disabled for this milestone so retry ownership remains explicit at the Graph layer.

## 8. Testing strategy

### Unit tests

Unit tests isolate RPC calls with mocks or monkeypatching and cover:

- threshold above, equal to and below balance
- correct conditional branch
- retry after transient RPC failure
- non-retryable errors
- retry exhaustion
- structured application error mapping
- unexpected exception propagation

### Integration tests

Integration tests use Anvil at:

```text
http://127.0.0.1:8545
Chain ID: 31337
```

They validate real Web3.py connectivity, balance retrieval and Graph execution.

## 9. Testing principles learned

1. State, Node, Routing and Tool should have clear responsibilities.
2. A Node returns a state update rather than reconstructing the entire state.
3. Conditional routing decides the next node; nodes perform the work.
4. Unit tests isolate external services; integration tests validate real cooperation.
5. Monkeypatch where the object is looked up by the code under test.
6. Use minimum-unit integers for on-chain asset comparisons.
7. Retry only explicitly classified transient failures.
8. Never convert an RPC failure into a fake zero-balance result.
9. Do not silently swallow unexpected programming errors.

## 10. Validation record

Historical M1 validation:

| Check | Result |
|---|---:|
| Unit tests | 10 passed |
| Integration tests | 3 passed |
| Ruff | Passed |
| CLI normal mode | Passed |
| CLI verbose mode | Passed |
| Invalid address handling | Passed |
| RPC retry exhaustion | Passed |
| CLI failure exit code | 1 |

These numbers describe the M1 validation performed at the milestone and are not a substitute for rerunning the current test suite after later changes.

## 11. M1 Git checkpoint

```text
a6db960 — M1 deterministic Web3 agent
```

## 12. Relationship to later milestones

M1 is the deterministic execution foundation. M2 adds structured natural-language intent extraction before entering this execution path. M3 adds controlled conversation state and tool calling around the same deterministic tools.

The M1 RPC and precision boundaries remain valid constraints for all later milestones.
