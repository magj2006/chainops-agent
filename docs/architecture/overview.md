# ChainOps Agent Architecture

> Current milestone: M1 — Deterministic Web3 Agent
> Runtime: Python 3.12, LangGraph, Web3.py, local Anvil JSON-RPC

## 1. Purpose and current scope

ChainOps Agent is being built as an engineering learning project for a Web3 AI agent. The project is developed incrementally: the current M1 implementation is intentionally deterministic and does not use an LLM to decide what to do.

M1 implements one narrow workflow: query an Ethereum address's native ETH balance, compare it with a configured threshold, and return an eligibility result. This small workflow establishes the application structure, graph orchestration, Web3 integration boundary, error contract, retries, CLI, and tests that later milestones can extend.

## 2. Current workflow

```mermaid
flowchart TD
    START([START]) --> GB[get_balance]
    GB --> CBC[check_balance]
    CBC -->|balance >= threshold| EL[eligible_node]
    CBC -->|balance < threshold| IN[insufficient_node]
    EL --> END([END])
    IN --> END
```

The graph has two decision branches:

- When `balance_wei >= threshold_wei`, the agent follows `eligible_node`.
- When `balance_wei < threshold_wei`, the agent follows `insufficient_node`.

The comparison is performed in integer Wei. The workflow does not convert balances to floating-point ETH for the decision, avoiding floating-point precision errors.

## 3. Runtime data flow

1. The CLI parses the target Ethereum address and the threshold expressed in ETH.
2. The application entry point converts the threshold to Wei using decimal-safe arithmetic.
3. `run_balance_check` invokes the compiled LangGraph with the initial state.
4. `get_balance` calls the EVM integration tool to query the address's native ETH balance.
5. `check_balance` compares `balance_wei` with `threshold_wei` and records the decision state.
6. The conditional edge routes execution to `eligible_node` or `insufficient_node`.
7. The application returns an `AgentExecutionResult`; the CLI prints the result or a known operational error and exits with an appropriate status.

## 4. State contract

The graph state is defined in `src/chainops_agent/state.py` as a `TypedDict` named `AgentState`.

The state carries the workflow inputs and outputs, including:

- `address`: target Ethereum address.
- `threshold_wei`: comparison threshold as an integer number of Wei.
- `balance_wei`: queried native ETH balance as an integer number of Wei.
- `is_eligible`: boolean decision produced by the comparison node.
- `message`: human-readable result message.

Graph nodes return partial state updates. LangGraph merges those updates into the current state; a node does not need to reconstruct and return every existing state key.

## 5. Module responsibilities

| Path | Responsibility |
|---|---|
| `src/chainops_agent/main.py` | CLI argument parsing, logging configuration, exit codes, and user-facing output. |
| `src/chainops_agent/application.py` | Application entry point; invokes the graph and maps expected exceptions to `AgentExecutionResult`. |
| `src/chainops_agent/state.py` | Defines the graph's typed state contract. |
| `src/chainops_agent/nodes.py` | Implements graph node functions and their state updates. |
| `src/chainops_agent/routing.py` | Implements the conditional routing decision after the balance comparison. |
| `src/chainops_agent/graph.py` | Builds and compiles the LangGraph workflow and configures the node retry policy. |
| `src/chainops_agent/errors.py` | Defines application-level exception types. |
| `src/chainops_agent/tools/evm.py` | Encapsulates Web3.py provider configuration and native ETH balance lookup. |
| `scripts/check_chain.py` | Small diagnostic script for checking the local RPC connection, chain ID, and block height. |
| `scripts/visualize_graph.py` | Prints graph nodes, edges, and Mermaid representation. |
| `tests/unit/` | Fast tests using fakes and monkeypatch; does not require Anvil. |
| `tests/integration/` | Tests that call a running local Anvil JSON-RPC endpoint. |

## 6. Integration boundary and error handling

The EVM tool is the boundary between the workflow and the blockchain RPC service.

- It uses Web3.py's `HTTPProvider` to communicate with the configured RPC URL.
- The HTTP request timeout is configured so a stalled endpoint does not block indefinitely.
- Provider exception retries are disabled; the graph-level retry policy owns retry behavior for this milestone.
- Transport connection and timeout failures are normalized to `RpcUnavailableError`.
- Invalid addresses are rejected as `InvalidAddressError` before the balance query.

The application layer maps known exceptions to stable error codes:

| Exception | Application error code | Retry behavior |
|---|---|---|
| `InvalidAddressError` | `INVALID_ADDRESS` | Not retried. |
| `RpcUnavailableError` | `RPC_UNAVAILABLE` | Eligible for retry at the `get_balance` node. |
| Unexpected exceptions | Not mapped to a known code | Propagate for diagnosis. |

This separation prevents CLI output and graph logic from depending directly on low-level HTTP exception types.

## 7. Retry policy

The retry policy is attached only to the `get_balance` node:

| Parameter | Configured value |
|---|---:|
| `max_attempts` | `3` |
| `initial_interval` | `0.2` seconds |
| `backoff_factor` | `2.0` |
| `max_interval` | `1.0` second |
| `jitter` | `False` |
| `retry_on` | `RpcUnavailableError` |

`max_attempts=3` includes the initial execution. A transient RPC failure can therefore result in one initial attempt and at most two retries. Invalid input and unexpected programming errors are not retried by this policy.

## 8. Test strategy

### Unit tests

Unit tests use deterministic fakes and monkeypatching to validate:

- Balance threshold boundaries (`=`, one Wei above, and one Wei below).
- The correct conditional graph branch.
- Retry after transient `RpcUnavailableError` failures.
- Immediate propagation of non-retryable exceptions.
- The maximum retry attempt count.
- Application error mapping and propagation of unexpected exceptions.

Run:

```fish
uv run pytest -v
```

The default pytest configuration points at `tests/unit`, so Anvil is not required for this command.

### Integration tests

Integration tests require Anvil to be running at `http://127.0.0.1:8545` with chain ID `31337`. They validate the actual JSON-RPC connection, balance retrieval, and graph execution against the local chain.

Run:

```fish
uv run pytest tests/integration -v
```

## 9. Local development tools

- `uv` manages the Python project, dependencies, virtual environment, and lockfile.
- `pytest` runs unit and integration tests.
- `ruff` checks Python code quality and formatting-related rules.
- Anvil provides a local EVM JSON-RPC node for reproducible integration tests.
- `web3.py` provides the Python interface to the EVM JSON-RPC endpoint.
- LangGraph models the workflow as nodes, edges, conditional routing, shared state, and node retry policy.

## 10. Current limitations

M1 is a deterministic baseline, not yet an autonomous transaction agent.

- The workflow supports one read-only operation: native ETH balance lookup.
- It uses a configured local RPC endpoint; provider selection and failover are not implemented.
- There is no LLM planning, RAG, wallet signing, transaction construction, simulation, human approval, MCP integration, or multi-agent orchestration yet.
- Retry handling covers the normalized RPC-unavailable exception; rate-limit classification, circuit breakers, and provider failover are outside M1 scope.

These are intentionally deferred so the current workflow remains small, testable, and understandable.
