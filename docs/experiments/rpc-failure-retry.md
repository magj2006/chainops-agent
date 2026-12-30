# RPC Failure and Retry Experiment

> Project: ChainOps Agent
> Milestone: M1 — Deterministic Web3 Agent
> Status: Completed

## 1. Experiment objective

This experiment verifies how the agent behaves when the Ethereum JSON-RPC endpoint is unavailable, and confirms that retry behavior is controlled at the LangGraph node layer rather than being unintentionally multiplied by retries inside the Web3 provider.

The experiment covers four questions:

1. Does an RPC connection failure become a predictable application-level exception?
2. Does LangGraph retry only the RPC operation that is eligible for retry?
3. Does the graph stop after the configured maximum number of attempts?
4. Does the application convert a known infrastructure failure into a stable result for the CLI, without hiding unexpected programming errors?

## 2. Components involved

| Component | Responsibility in this experiment |
|---|---|
| `src/chainops_agent/tools/evm.py` | Calls the Ethereum JSON-RPC endpoint and normalizes connection/timeout failures. |
| `src/chainops_agent/errors.py` | Defines `RpcUnavailableError` and `InvalidAddressError`. |
| `src/chainops_agent/nodes.py` | Invokes the balance tool from the `get_balance` graph node. |
| `src/chainops_agent/graph.py` | Configures LangGraph's retry policy for the `get_balance` node. |
| `src/chainops_agent/application.py` | Converts known domain/infrastructure exceptions into `AgentExecutionResult`. |
| `tests/unit/test_graph.py` | Tests retry counts and the non-retry path with deterministic fakes. |
| `tests/unit/test_application.py` | Tests application-level error mapping and unexpected exception propagation. |
| `tests/integration/test_anvil.py` | Exercises the real local Anvil JSON-RPC endpoint. |

## 3. Failure normalization at the RPC boundary

The EVM tool uses Web3.py's `HTTPProvider` with a finite request timeout and disables its exception retry configuration:

- RPC endpoint: `http://127.0.0.1:8545`
- Request timeout: 3 seconds
- Provider exception retries: disabled with `exception_retry_configuration=None`

Connection and timeout exceptions from the HTTP transport are translated into `RpcUnavailableError`.

This creates a stable boundary between infrastructure details and the rest of the application. The graph does not need to know which low-level HTTP exception occurred; it only needs to know that the RPC service is currently unavailable.

Invalid Ethereum addresses are rejected before making the RPC request and raise `InvalidAddressError`. They are input errors, not transient infrastructure failures, so retrying them would not help.

## 4. LangGraph retry policy

The `get_balance` node is configured with the following policy:

| Setting | Value | Meaning |
|---|---:|---|
| `max_attempts` | `3` | Maximum number of executions, including the first attempt. |
| `initial_interval` | `0.2` seconds | Initial delay before a retry. |
| `backoff_factor` | `2.0` | Multiplier applied to the delay after each failed attempt. |
| `max_interval` | `1.0` second | Upper bound for the retry delay. |
| `jitter` | `False` | Disables randomized delay for reproducible local tests. |
| `retry_on` | `RpcUnavailableError` | Only this exception type is eligible for retry. |

The policy is attached to `get_balance`, not to the entire graph. This keeps retries close to the operation that can transiently fail and avoids rerunning unrelated nodes.

With these settings, a retry sequence has at most three attempts. The configured backoff starts at 0.2 seconds and grows by the factor of 2, subject to the 1.0-second cap. Jitter is disabled so unit-test behavior is predictable.

## 5. Test cases and observed results

### Case A — transient failure, then success

A fake balance function raises `RpcUnavailableError` on its first two invocations and returns a balance on the third.

Expected result:

- The graph retries the `get_balance` node.
- The third attempt succeeds.
- The fake function is called exactly three times.
- The graph proceeds to the balance-check and decision nodes.

Observed result: passed. The invocation count was 3 and the graph completed.

### Case B — non-retryable exception

A fake balance function raises `ValueError`.

Expected result:

- `ValueError` does not match `retry_on=RpcUnavailableError`.
- The node is not retried.
- The exception propagates immediately from graph execution.
- The fake function is called exactly once.

Observed result: passed. The invocation count was 1.

### Case C — RPC unavailable for all attempts

A fake balance function raises `RpcUnavailableError` on every invocation.

Expected result:

- LangGraph executes the node no more than three times.
- After the final failed attempt, the exception propagates out of graph execution.
- The fake function is called exactly three times.

Observed result: passed. The invocation count was 3 and the final exception was `RpcUnavailableError`.

### Case D — application-layer error mapping

The application layer is tested with a fake graph that raises known exceptions.

Expected result:

- `InvalidAddressError` becomes an unsuccessful `AgentExecutionResult` with error code `INVALID_ADDRESS`.
- `RpcUnavailableError` becomes an unsuccessful result with error code `RPC_UNAVAILABLE`.
- An unexpected exception such as `RuntimeError` is not silently converted into a known business error; it propagates.

Observed result: passed.

### Case E — real local RPC endpoint unavailable

Anvil is stopped and the CLI is run against the configured local RPC endpoint.

Expected result:

- The RPC operation fails.
- The infrastructure failure is surfaced as `RPC_UNAVAILABLE` at the CLI boundary.
- The CLI exits with a non-zero status.
- No misleading balance or eligibility result is printed.

Observed result: passed. The CLI reported `RPC_UNAVAILABLE` and the shell exit status was `1`.

## 6. Why provider retries are disabled

There are two potential retry layers:

1. Web3.py's HTTP provider / transport layer.
2. LangGraph's node retry policy.

Leaving both layers active can make the total number of network requests difficult to reason about. A single LangGraph attempt might itself trigger multiple provider attempts, multiplying the actual request count and making latency harder to predict.

For this milestone, provider exception retries are disabled and LangGraph owns the retry policy. That gives the application one explicit place to configure and test retry count, delay, and eligible exception types.

This is a deliberate milestone-level design choice. A production system may later introduce transport-specific retry requirements, rate-limit handling, circuit breakers, or provider failover, but those mechanisms should be designed together so that retries do not multiply unexpectedly.

## 7. Engineering conclusions

1. **Normalize low-level failures at the integration boundary.** The EVM tool translates transport failures into `RpcUnavailableError`, so graph and application code depend on a stable exception contract.
2. **Retry transient failures only.** A temporary RPC outage may recover; an invalid address or programming error will not be fixed by repeating the same operation.
3. **Scope retries to the failing node.** The `get_balance` node is retried without restarting the whole workflow.
4. **Count the first attempt.** `max_attempts=3` means one initial execution plus at most two retries, not three retries after the initial execution.
5. **Keep known operational errors distinct from unexpected bugs.** The application maps expected failures to stable error codes but allows unknown exceptions to surface for diagnosis.
6. **Test retry behavior deterministically.** Fakes and call counters verify the exact number of attempts without relying on a live network outage for unit tests.

## 8. Reproduction commands

Run unit tests (Anvil is not required):

```fish
uv run pytest tests/unit/test_graph.py tests/unit/test_application.py -v
```

Run integration tests (Anvil must be running at `http://127.0.0.1:8545`):

```fish
uv run pytest tests/integration -v
```

Run the CLI while Anvil is available:

```fish
uv run chainops-agent --address 0x70997970C51812dc3A010C7d01b50e0d17dc79C8 --threshold-eth 100
```

For the unavailable-RPC experiment, stop Anvil and run the same command. The expected application error code is `RPC_UNAVAILABLE`, and the process should exit with status `1`.

## 9. M1 validation record

The completed M1 validation reported:

- Unit tests: 10 passed.
- Integration tests: 3 passed.
- Ruff: all checks passed after import sorting.
- Normal CLI execution: passed.
- Verbose logging: application logs were visible without enabling noisy Web3.py / urllib3 debug output.
- Unavailable-RPC CLI path: returned `RPC_UNAVAILABLE` and a non-zero exit status.

These results record the validation performed during M1. Re-run the commands above before creating the final Git commit if code or dependencies have changed since that validation.
