# ChainOps Agent

> A staged engineering project for building a Web3 AI agent with deterministic execution boundaries.

## Current status

**Current milestone: M3 — Agent Orchestration & Tool Calling (in progress)**

Completed milestones:

| Milestone | Status | Main result |
|---|---|---|
| M1 | Completed | Deterministic ETH balance workflow with LangGraph, Web3.py, Anvil, retries, structured errors and tests |
| M2.1–M2.3 | Completed | Pydantic intent contract, deterministic intent extraction, application integration, ETH→Wei precision boundary and autospec tests |
| M2.4 | Completed | Ollama/Qwen3.5 9B structured intent extraction with JSON Schema, Pydantic validation, bounded repair and real integration tests |
| M3 | In progress | Conversation state, controlled tool registry, policy gate and LLM tool calling |

## Project goal

ChainOps Agent is built incrementally so that LLM capabilities are added without weakening deterministic Web3 execution boundaries.

The central design principle is:

```text
LLM proposes intent or tool calls
        ↓
Application validates the proposal
        ↓
Policy decides whether execution is allowed
        ↓
Deterministic tool executes
        ↓
Result returns to the agent
```

The LLM is not treated as a trusted execution environment.

## Current architecture

### M1 deterministic execution

```text
Input
  ↓
Application Layer
  ↓
LangGraph
  ↓
ETH Balance Tool
  ↓
web3.py
  ↓
Ethereum JSON-RPC
```

### M2 intent pipeline

```text
Natural Language
       ↓
IntentExtractor
       ├── DeterministicIntentExtractor
       └── OllamaIntentExtractor
       ↓
AgentIntent (Pydantic)
       ↓
Application Policy
       ↓
M1 Deterministic Execution
```

### M3 target architecture

```text
User
 ↓
Conversation State
 ↓
LLM
 ↓
Tool Call Proposal
 ↓
Tool Policy Gate
 ↓
Tool Registry
 ↓
Tool Executor
 ↓
Web3 / RPC
 ↓
Tool Result
 ↓
LLM
 ↓
Final Response
```

M3 is being implemented so that the model can select tools, but tool execution remains controlled by application code.

## Technology stack

- Python 3.12+
- `uv` for dependency and environment management
- LangGraph for workflow orchestration
- Pydantic v2 for trusted structured data contracts
- Ollama for local LLM inference
- Qwen3.5 9B for the current local model
- Web3.py for Ethereum JSON-RPC access
- Foundry Anvil for deterministic local EVM integration tests
- pytest for unit and integration tests
- Ruff for linting and formatting

## Key components

| Path | Responsibility |
|---|---|
| `src/chainops_agent/application.py` | Application boundary, Intent dispatch and execution result mapping |
| `src/chainops_agent/intent.py` | Pydantic `AgentIntent` contract |
| `src/chainops_agent/intent_extractor.py` | Extractor protocol and deterministic extractor |
| `src/chainops_agent/llm_intent_extractor.py` | Ollama structured intent extraction |
| `src/chainops_agent/state.py` | M1 deterministic graph state |
| `src/chainops_agent/tools/evm.py` | EVM JSON-RPC integration boundary |
| `src/chainops_agent/graph.py` | M1 LangGraph workflow and retry policy |
| `src/chainops_agent/nodes.py` | M1 workflow nodes |
| `src/chainops_agent/errors.py` | Stable application/infrastructure exceptions |
| `tests/unit/` | Fast deterministic unit tests |
| `tests/integration/` | Anvil and Ollama integration tests |
| `docs/` | Milestone records, architecture and experiments |
| `src/chainops_agent/conversation_state.py` | M3 conversation state |
| `src/chainops_agent/tools/definitions.py` | Explicit tool contracts and input schemas |
| `src/chainops_agent/tools/registry.py` | Registered tool lookup and invocation |

## Intent contract

The current supported operation is:

```text
get_eth_balance
```

`AgentIntent` contains:

- `intent`
- `address`
- `threshold_eth`
- `needs_clarification`

The model output is not trusted simply because it came from structured output. Pydantic validation remains the application-side contract.

## Precision boundary

Ethereum balances are represented internally in Wei.

```text
1 ETH = 10^18 Wei
```

User/model decimal input is converted with `Decimal`, never binary floating point.

For example:

```text
0.25 ETH
→ 250000000000000000 Wei
```

## Testing

### Unit tests

```fish
uv run pytest -v
```

### Anvil integration tests

Start Anvil first:

```fish
anvil
```

Then:

```fish
uv run pytest tests/integration -v
```

### Ollama integration tests

The real Ollama tests are opt-in because they depend on a running local Ollama service and a downloaded model:

```fish
RUN_OLLAMA_INTEGRATION=1 \
CHAINOPS_OLLAMA_MODEL=qwen3.5:9b \
OLLAMA_BASE_URL=http://localhost:11434 \
uv run pytest tests/integration/test_ollama_intent.py -v
```

## Engineering rules

1. LLM output must pass a typed application contract before execution.
2. Tools are registered explicitly; the model never discovers arbitrary Python functions.
3. Tool parameters are validated before execution.
4. Read-only operations and side-effecting operations must have different policy boundaries.
5. Only transient failures are retried, and retry ownership must be explicit.
6. Unexpected programming errors are not silently converted into business errors.
7. Unit tests should prefer `create_autospec()` or `autospec=True` when mocking real interfaces.
8. Every meaningful milestone ends with a dedicated Git commit and a documentation update.

## Milestone history

| Commit | Milestone | Description |
|---|---|---|
| `a6db960` | M1 | Deterministic Web3 Agent |
| `a2eaa3c` | M2.3 | Integrate validated intents with balance application |
| `aac29ed` | M2.4 | Add Ollama structured intent extraction |
| `5b31e01` | M3.1 | Add agent conversation state |
| `67c30b5` | M3.2 | Add explicit tool registry |

## Documentation

- `docs/architecture-overview.md` — current architecture and boundaries
- `docs/01-deterministic-web3-agent.md` — M1 learning and implementation record
- `docs/02-llm-intent-and-structured-output.md` — M2 implementation record
- `docs/03-tool-definition-and-registry.md` — M3 implementation record
- `docs/rpc-failure-retry.md` — M1 RPC retry experiment

## Current limitations

The project does not yet implement:

- arbitrary tool discovery
- transaction signing
- wallet key management
- transaction simulation
- autonomous fund transfers
- human approval for side effects
- production provider failover
- MCP or multi-agent orchestration

These capabilities are intentionally introduced only after the tool-calling and policy boundaries are established.
