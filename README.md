# ChainOps Agent

> A staged engineering project for building a Web3 AI agent with deterministic execution boundaries.

## Current status

**Current milestone: M3.3 — Tool Policy Gate (in progress)**

Completed milestones:

| Milestone | Status | Main result |
|---|---|---|
| M1 | Completed | Deterministic ETH balance workflow with LangGraph, Web3.py, Anvil, retries, structured errors and tests |
| M2.1–M2.3 | Completed | Pydantic intent contract, deterministic intent extraction, application integration, ETH→Wei precision boundary and autospec tests |
| M2.4 | Completed | Ollama/Qwen3.5 9B structured intent extraction with JSON Schema, Pydantic validation, bounded repair and real integration tests |
| M3.1 | Completed | Conversation/message state with LangGraph `MessagesState` |
| M3.2 | Completed | Explicit tool definitions, Pydantic tool schemas and tool registry |
| M3.3 | In progress | Tool allowlist, read-only execution policy and tool-call execution budget |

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

### M1 — deterministic execution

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

### M2 — intent pipeline

```text
Natural Language
       ↓
IntentExtractor
       ├── DeterministicIntentExtractor
       └── OllamaIntentExtractor
       ↓
AgentIntent
       ↓
Pydantic Validation
       ↓
Application Layer
       ↓
M1 Deterministic Execution
```

### M3 — controlled tool calling

```text
User
  ↓
Conversation State
  ↓
LLM
  ↓
Tool Call Proposal
  ↓
Argument Schema Validation
  ↓
Tool Policy Gate
  ↓
Tool Registry
  ↓
Deterministic Tool Executor
  ↓
Web3 / RPC
  ↓
Tool Result
  ↓
Conversation State
  ↓
LLM
  ↓
Final Response
```

The model may propose a tool call, but it does not receive unrestricted access to Python functions, Web3 providers, RPC endpoints or signing keys.

## Technology stack

- Python 3.12+
- `uv` for Python environment and dependency management
- LangGraph for stateful agent orchestration
- Pydantic v2 for trusted structured data contracts
- Ollama for local LLM inference
- Qwen3.5 9B for the current local model
- Web3.py for Ethereum JSON-RPC interaction
- Foundry Anvil for deterministic local EVM integration tests
- pytest for unit and integration testing
- Ruff for linting and formatting
- Git for milestone-level version control

## Key components

| Path | Responsibility |
|---|---|
| `src/chainops_agent/application.py` | Application boundary, intent dispatch and stable execution-result mapping |
| `src/chainops_agent/intent.py` | Trusted Pydantic `AgentIntent` contract |
| `src/chainops_agent/intent_extractor.py` | Intent extractor protocol and deterministic implementation |
| `src/chainops_agent/llm_intent_extractor.py` | Ollama structured intent extraction |
| `src/chainops_agent/conversation_state.py` | M3 conversation/message state |
| `src/chainops_agent/state.py` | M1 deterministic execution state |
| `src/chainops_agent/graph.py` | M1 LangGraph execution graph and RPC retry policy |
| `src/chainops_agent/nodes.py` | M1 execution nodes |
| `src/chainops_agent/routing.py` | M1 conditional routing |
| `src/chainops_agent/tools/evm.py` | Web3.py / Ethereum JSON-RPC integration boundary |
| `src/chainops_agent/tools/definitions.py` | Explicit tool contracts and Pydantic input schemas |
| `src/chainops_agent/tools/registry.py` | Explicit tool registration, lookup and invocation |
| `src/chainops_agent/tools/policy.py` | M3.3 execution policy and authorization decision layer |
| `src/chainops_agent/errors.py` | Stable infrastructure, domain and tool-related exceptions |
| `tests/unit/` | Deterministic unit tests |
| `tests/integration/` | Anvil and real Ollama integration tests |
| `docs/architecture/` | Current architecture documentation |
| `docs/learning/` | Milestone implementation and learning records |
| `docs/experiments/` | Reproducible engineering experiments |

## Current supported operation

The only supported Web3 operation is:

```text
get_eth_balance
```

The current tool:

- accepts an Ethereum address
- validates the address
- reads the native ETH balance
- returns the result as integer Wei
- does not sign transactions
- does not submit transactions
- does not access private keys

## Intent contract

`AgentIntent` currently contains:

```text
intent
address
threshold_eth
needs_clarification
```

The only executable intent currently supported is:

```text
get_eth_balance
```

Structured LLM output is never considered trusted solely because it was returned using a JSON Schema.

The application validates all model output through Pydantic before execution.

## Precision boundary

Ethereum balances are represented internally in Wei.

```text
1 ETH = 10^18 Wei
```

Decimal user input is converted using `Decimal`.

Binary floating point is not used for exact asset quantities.

Example:

```text
0.25 ETH
        ↓
250000000000000000 Wei
```

## Tool architecture

M3.2 establishes three distinct concepts:

```text
Tool Definition
      ↓
Tool Registry
      ↓
Tool Executor
```

### Tool Definition

A `ToolDefinition` contains:

- tool name
- description
- Pydantic argument schema
- executor
- read-only metadata

### Tool Registry

`ToolRegistry` defines the explicit set of tools available to the application.

The registry does not discover arbitrary Python functions.

Unknown tools are rejected.

Duplicate tool registration is rejected.

### Tool Policy

Tool registration alone does not grant permission to execute.

M3.3 introduces a separate policy boundary:

```text
Tool Registry
      ↓
Tool exists
      ↓
Schema validation
      ↓
Tool Policy Gate
      ↓
ALLOW / DENY
      ↓
Executor
```

This separation is intentional.

## M3.3 policy direction

The current M3.3 design uses:

```text
allowed_tools
read_only_only
max_tool_calls
```

The default policy is expected to allow:

```text
get_eth_balance
```

and reject side-effecting tools.

The execution budget is currently designed around a maximum of three authorized tool calls per agent run.

The counter is consumed when a tool call is authorized, before execution.

This prevents repeated execution failures from being used to replenish or bypass the tool-call budget.

## Testing

### Unit tests

```fish
uv run pytest -v
```

Unit tests must remain deterministic and must not require Anvil or Ollama.

### Anvil integration tests

Start Anvil:

```fish
anvil
```

Then:

```fish
uv run pytest tests/integration -v
```

### Ollama integration tests

Real Ollama integration tests are opt-in:

```fish
RUN_OLLAMA_INTEGRATION=1 \
CHAINOPS_OLLAMA_MODEL=qwen3.5:9b \
OLLAMA_BASE_URL=http://localhost:11434 \
uv run pytest tests/integration/test_ollama_intent.py -v
```

### Code quality

```fish
uv run ruff check .
uv run ruff format --check .
git diff --check
```

## Engineering rules

1. LLM output must pass a typed application contract before execution.
2. Tools are registered explicitly; the model never discovers arbitrary Python functions.
3. Tool parameters are validated before execution.
4. Tool existence and tool authorization are separate decisions.
5. Read-only operations and side-effecting operations use different policy boundaries.
6. Only explicitly classified transient failures are retried.
7. Retry ownership is explicit.
8. Unexpected programming errors are not silently converted into business errors.
9. Unit tests should prefer `create_autospec()` or `autospec=True` when mocking existing interfaces.
10. Exact blockchain quantities use integer minimum units.
11. Every meaningful milestone receives an independent Git commit.
12. Every meaningful milestone receives corresponding documentation updates.
13. Planned features must never be described as implemented features.

## Milestone history

| Commit | Milestone | Description |
|---|---|---|
| `a6db960` | M1 | Complete deterministic Web3 agent |
| `a2eaa3c` | M2.3 | Integrate validated intents with balance application |
| `aac29ed` | M2.4 | Add Ollama structured intent extraction |
| `5b31e01` | M3.1 | Add agent conversation state |
| `67c30b5` | M3.2 | Add explicit tool registry |
| `44a81ad` | Documentation | Update current architecture documentation |

M3.3 receives its own commit only after implementation, test validation and documentation are complete.

## Documentation

### Architecture

- `docs/architecture/overview.md` — current system architecture and security boundaries

### Learning records

- `docs/learning/01-deterministic-web3-agent.md` — M1 implementation record
- `docs/learning/02-llm-intent-and-structured-output.md` — M2 implementation record
- `docs/learning/03-tool-definition-and-registry.md` — M3.2 implementation record
- `docs/learning/04-tool-policy-gate.md` — M3.3 design and implementation record

### Experiments

- `docs/experiments/rpc-failure-retry.md` — M1 RPC retry experiment

## Current limitations

The project does not yet implement:

- arbitrary tool discovery
- transaction signing
- wallet key management
- transaction simulation
- autonomous fund transfers
- token swaps
- contract approvals
- human approval for side effects
- production provider failover
- MCP orchestration
- multi-agent orchestration
- autonomous unrestricted tool execution

These capabilities are intentionally introduced only after deterministic execution, tool registration and policy boundaries are established.
