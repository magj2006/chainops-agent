# RPC Failure and Retry Experiment

> Project: ChainOps Agent
> Milestone: M1 — Deterministic Web3 Agent
> Status: Completed

## 1. Experiment objective

This experiment verifies how the agent behaves when the Ethereum JSON-RPC endpoint is unavailable, and confirms that retry behavior is controlled at the LangGraph node layer rather than being unintentionally multiplied by provider-level retries.

The experiment answers four questions:

1. Does an RPC connection failure become a predictable application exception?
2. Does LangGraph retry only the RPC operation that is eligible for retry?
3. Does execution stop after the configured maximum number of attempts?
4. Does the application convert known infrastructure failure into a stable result without hiding unexpected programming errors?

## 2. Components involved

| Component | Responsibility |
|---|---|
| `src/chainops_agent/tools/evm.py` | Calls Ethereum JSON-RPC and normalizes transport failures |
| `src/chainops_agent/errors.py` | Defines `RpcUnavailableError` and `InvalidAddressError` |
| `src/chainops_agent/nodes.py` | Calls the EVM balance tool from the Graph node |
| `src/chainops_agent/graph.py` | Owns the LangGraph RetryPolicy |
| `src/chainops_agent/application.py` | Maps known errors to `AgentExecutionResult` |
| `tests/unit/test_graph.py` | Deterministic retry tests |
| `tests/unit/test_application.py` | Application error-mapping tests |
| `tests/integration/test_anvil.py` | Real local Anvil integration tests |

## 3. Failure normalization

The EVM tool uses a finite HTTP request timeout and disables provider exception retries for this milestone.

```text
HTTP transport failure
        ↓
RpcUnavailableError
        ↓
LangGraph RetryPolicy
```

Invalid Ethereum addresses are rejected before the RPC request and are not retried.

This gives the Graph a stable infrastructure contract rather than requiring it to understand individual HTTP transport exceptions.

## 4. Retry policy

| Setting | Value | Meaning |
|---|---:|---|
| `max_attempts` | `3` | Maximum total executions, including the first attempt |
| `initial_interval` | `0.2 s` | Initial retry delay |
| `backoff_factor` | `2.0` | Exponential backoff multiplier |
| `max_interval` | `1.0 s` | Maximum retry interval |
| `jitter` | `False` | Deterministic behavior for tests |
| `retry_on` | `RpcUnavailableError` | Only transient RPC failures are retried |

The policy is attached to `get_balance`, not the entire Graph.

## 5. Failure experiments

### Case A — transient failure, then success

```text
Attempt 1 → RpcUnavailableError
Attempt 2 → RpcUnavailableError
Attempt 3 → success
```

Expected and observed behavior:

- exactly three calls
- third attempt succeeds
- Graph continues to balance comparison and routing

### Case B — non-retryable exception

```text
Attempt 1 → ValueError
```

Expected and observed behavior:

- no retry
- exception propagates immediately
- exactly one call

### Case C — retry exhaustion

```text
Attempt 1 → failure
Attempt 2 → failure
Attempt 3 → failure
             ↓
       RetryPolicy exhausted
             ↓
       Application Layer
             ↓
       RPC_UNAVAILABLE
```

Expected and observed behavior:

- no more than three attempts
- final exception is `RpcUnavailableError`
- CLI/application reports `RPC_UNAVAILABLE`

### Case D — application error mapping

Known exceptions are converted to stable results:

| Exception | Error code |
|---|---|
| `InvalidAddressError` | `INVALID_ADDRESS` |
| `RpcUnavailableError` | `RPC_UNAVAILABLE` |
| Unexpected `RuntimeError` | Propagated |

### Case E — real local RPC unavailable

With Anvil stopped:

- the RPC request fails
- no fake zero balance is produced
- `RPC_UNAVAILABLE` reaches the application/CLI boundary
- the process exits non-zero

The recorded M1 experiment observed exit status `1`.

## 6. Why provider retries are disabled

Two retry layers can otherwise multiply actual network requests:

1. provider/transport retry
2. LangGraph node retry

Keeping retry ownership in one place makes attempt counts, latency and tests easier to reason about.

This is a milestone-level design choice. Production systems may later introduce rate-limit handling, circuit breakers or provider failover, but those mechanisms must be designed together so retries do not multiply unexpectedly.

## 7. Engineering conclusions

1. Normalize low-level failures at the integration boundary.
2. Retry only explicitly classified transient failures.
3. Scope retries to the operation that can transiently fail.
4. Count the first execution as an attempt.
5. Keep known operational errors distinct from unexpected program errors.
6. Test retry behavior deterministically.

## 8. Relationship to later milestones

M2 adds an LLM intent layer above this deterministic boundary. M2 model-output repair is intentionally separate from RPC retry.

M3 adds tool calling, but the RPC retry contract remains owned by the deterministic execution layer. The LLM must not bypass this boundary or implement its own uncontrolled RPC retry loop.

## 9. Reproduction commands

### Unit tests

```fish
uv run pytest tests/unit/test_graph.py tests/unit/test_application.py -v
```

### Anvil integration tests

With Anvil running:

```fish
uv run pytest tests/integration -v
```

### Unavailable-RPC experiment

Stop Anvil and run the normal CLI command. The expected application error is `RPC_UNAVAILABLE` and the process should exit with status `1`.
