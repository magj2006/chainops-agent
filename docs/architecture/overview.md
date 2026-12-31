# ChainOps Agent Architecture

> Current milestone: M3 — Agent Orchestration & Tool Calling (in progress)
> Completed baseline: M1 deterministic execution + M2 structured intent pipeline
> Runtime: Python 3.12+, LangGraph, Pydantic, Ollama, Web3.py, Foundry Anvil

## 1. Purpose and current scope

ChainOps Agent is an incremental engineering project for building a Web3 AI agent while keeping execution deterministic and policy-controlled.

M1 established the deterministic blockchain execution path. M2 added natural-language intent extraction and structured LLM output. M3 now introduces conversation state and controlled tool calling.

The current system supports one read-only blockchain operation:

```text
get_eth_balance
```

M3 does not yet grant the model unrestricted access to Python functions or blockchain operations.

## 2. Architectural principles

### 2.1 LLM is an untrusted proposer

The model may propose:

- an intent
- a tool name
- tool arguments
- a conversational response

The application decides whether that proposal is valid and executable.

### 2.2 Deterministic execution boundary

The execution boundary is:

```text
LLM
 ↓
Structured output
 ↓
Pydantic validation
 ↓
Application policy
 ↓
Tool registry
 ↓
Deterministic executor
```

The model cannot bypass the application layer and directly call Web3.py or JSON-RPC.

### 2.3 Monetary precision

All on-chain amounts are represented internally in integer Wei.

```text
User/model decimal string
        ↓
Decimal
        ↓
Wei int
        ↓
Web3.py / Graph State
```

No floating-point arithmetic is used for exact asset amounts.

## 3. Current runtime architecture

### 3.1 M2 intent path

```text
User
  |
  v
Natural Language
  |
  v
IntentExtractor
  |
  +-----------------------------+
  |                             |
  v                             v
Deterministic             Ollama/Qwen3.5 9B
Extractor                 Structured Output
  |                             |
  +-------------+---------------+
                |
                v
          AgentIntent
           Pydantic
                |
                v
        Application Layer
                |
                v
        run_balance_check()
                |
                v
             LangGraph
                |
                v
          get_balance node
                |
                v
           Web3.py / RPC
```

### 3.2 M3 target path

```text
User
  |
  v
Conversation State
  |
  v
LLM
  |
  v
AI Message / Tool Call Proposal
  |
  v
Tool Policy Gate
  |
  v
Tool Registry
  |
  v
Tool Executor
  |
  v
Web3 / RPC
  |
  v
ToolMessage
  |
  v
Conversation State
  |
  v
LLM Final Response
```

## 4. State model

### 4.1 M1 deterministic state

`src/chainops_agent/state.py` defines the execution state used by the original balance workflow.

Conceptually:

```text
address
threshold_wei
balance_wei
eligible
message
```

It remains a stable deterministic execution contract.

### 4.2 M3 conversation state

M3 introduces a separate conversation state rather than mutating the M1 state contract.

Planned structure:

```python
class AgentConversationState(MessagesState, total=False):
    tool_call_count: int
```

`messages` is managed through LangGraph's message reducer semantics, while `tool_call_count` is maintained by application code as an execution-budget control.

## 5. Module responsibilities

| Path | Responsibility |
|---|---|
| `src/chainops_agent/application.py` | Application entry point, Intent dispatch, stable result/error mapping |
| `src/chainops_agent/intent.py` | Trusted Pydantic Intent contract |
| `src/chainops_agent/intent_extractor.py` | Extractor protocol and deterministic implementation |
| `src/chainops_agent/llm_intent_extractor.py` | Ollama `/api/chat` structured intent extraction |
| `src/chainops_agent/conversation_state.py` | M3 conversation/message state |
| `src/chainops_agent/state.py` | M1 deterministic graph state |
| `src/chainops_agent/graph.py` | M1 LangGraph graph and retry policy |
| `src/chainops_agent/nodes.py` | M1 execution nodes |
| `src/chainops_agent/routing.py` | M1 conditional routing |
| `src/chainops_agent/tools/evm.py` | Web3.py / JSON-RPC integration boundary |
| `src/chainops_agent/errors.py` | Domain, RPC and intent-extraction exceptions |
| `src/chainops_agent/tools/definitions.py` | Explicit tool contracts and input schemas |
| `src/chainops_agent/tools/registry.py` | Registered tool lookup and invocation |
| `tests/unit/` | Fast deterministic unit tests |
| `tests/integration/` | Anvil and real Ollama integration tests |

## 6. Error boundaries

Known failures are normalized at the layer where they become meaningful.

| Layer | Examples | Contract |
|---|---|---|
| Intent | invalid model JSON, invalid `AgentIntent` | `IntentExtractionError` family |
| Application | clarification, unsupported intent | `AgentExecutionResult` |
| RPC | connection/timeout failure | `RpcUnavailableError` |
| Input validation | invalid Ethereum address | `InvalidAddressError` |
| Unexpected programming error | bug, invariant violation | propagate for diagnosis |

The application does not catch all exceptions indiscriminately.

## 7. Retry boundaries

M1 RPC retry policy remains attached to the `get_balance` node.

M2 LLM intent repair is bounded separately at the extractor layer.

These retry domains must remain separate:

```text
LLM output repair
    !=
RPC retry
```

A model-output repair attempt must not accidentally rerun a blockchain operation.

## 8. Testing architecture

### Unit tests

Unit tests must not require a running Anvil or Ollama service.

External interfaces are replaced with deterministic test doubles. When mocking real interfaces, prefer `create_autospec()` or `autospec=True` so a stale mock signature cannot hide a production interface change.

### Integration tests

Anvil tests validate the real EVM execution boundary.

Ollama tests validate the real local structured-output provider.

The complete M2 integration test combines both:

```text
Natural Language
 ↓
Qwen3.5 9B
 ↓
AgentIntent
 ↓
Application
 ↓
LangGraph
 ↓
Anvil
```

## 9. Security boundary

The following sequence is prohibited:

```text
LLM → arbitrary Python function
LLM → direct RPC
LLM → private key
LLM → transaction signer
```

The desired sequence is:

```text
LLM
 ↓
Proposal
 ↓
Schema validation
 ↓
Policy validation
 ↓
Explicitly registered tool
 ↓
Deterministic execution
```

Side-effecting tools will require stronger controls than the current read-only balance tool.

## 10. Current supported operation

The only supported operation remains:

```text
get_eth_balance
```

The current system can:

- extract wallet address
- extract ETH threshold
- request clarification when information is ambiguous
- validate structured intent
- query native ETH balance
- compare balance against threshold

The current system cannot:

- sign transactions
- send ETH
- swap tokens
- approve contracts
- manage wallet keys

## 11. M3 roadmap

### M3.1 — Conversation State

- `MessagesState`
- message reducer semantics
- tool call execution counter
- deterministic state tests

### M3.2 — Tool Registry

- explicit tool registration
- tool schema
- parameter validation
- read-only metadata

### M3.3 — Tool Policy Gate

- allowlist
- execution permissions
- argument validation
- execution budget

### M3.4 — LLM Tool Calling

- Ollama tool declarations
- `tool_calls`
- `ToolMessage`
- controlled tool execution

### M3.5 — Agent Loop

- tool selection
- repeated tool calls
- termination conditions
- execution budget

### M3.6 — Human-in-the-loop

- interrupt
- approval state
- resume semantics

## 12. Milestone history

| Milestone | Commit | Status |
|---|---|---|
| M1 | `a6db960` | Completed |
| M2.3 | `a2eaa3c` | Completed |
| M2.4 | `aac29ed` | Completed |
| M3.1 | `5b31e01` | Completed |
