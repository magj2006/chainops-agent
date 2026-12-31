# ChainOps Agent Architecture

> Current milestone: M3.3 — Tool Policy Gate (in progress)
> Completed baseline: M1 deterministic execution + M2 structured intent + M3.1/M3.2 tool foundation
> Runtime: Python 3.12+, LangGraph, Pydantic, Ollama, Web3.py, Foundry Anvil

## 1. Purpose and current scope

ChainOps Agent is an incremental engineering project for building a Web3 AI agent while keeping blockchain execution deterministic and policy-controlled.

The project deliberately separates:

```text
Natural-language understanding
        ↓
Structured application data
        ↓
Policy
        ↓
Deterministic execution
        ↓
Blockchain RPC
```

The current system supports one read-only blockchain operation:

```text
get_eth_balance
```

M3 introduces controlled tool calling around this deterministic capability.

The LLM is not allowed to directly call Web3.py, JSON-RPC, private keys or transaction signing functions.

## 2. Architectural principles

### 2.1 LLM is an untrusted proposer

The model may propose:

- an intent
- a tool name
- tool arguments
- a conversational response

The model does not determine whether a proposal is authorized.

The application remains the authority that decides whether an operation can execute.

### 2.2 Deterministic execution boundary

The intended execution boundary is:

```text
LLM
 ↓
Structured proposal
 ↓
Schema validation
 ↓
Application validation
 ↓
Tool Registry
 ↓
Tool Policy Gate
 ↓
Deterministic Executor
 ↓
Web3 / RPC
```

The LLM cannot bypass this sequence.

### 2.3 Capability exposure is explicit

The Agent does not automatically expose every Python function as an LLM tool.

A capability must first be:

```text
defined
  ↓
registered
  ↓
policy-approved
  ↓
executed
```

This is a capability-based design rather than automatic function discovery.

### 2.4 Monetary precision

Exact blockchain quantities use integer minimum units.

For Ethereum:

```text
1 ETH = 10^18 Wei
```

The conversion path is:

```text
User/model decimal string
        ↓
Decimal
        ↓
Wei integer
        ↓
Deterministic execution
```

No binary floating-point arithmetic is used for exact asset quantities.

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

### 3.2 M3.1/M3.2 foundation

M3.1 adds conversation state:

```text
messages
tool_call_count
```

M3.2 adds explicit tool definitions and a registry:

```text
Conversation State
        ↓
Tool Definition
        ↓
Tool Registry
        ↓
Validated Tool Arguments
        ↓
Deterministic Executor
```

### 3.3 M3.3 policy architecture

M3.3 introduces the authorization boundary:

```text
Tool Call Proposal
        |
        v
Tool Registry Lookup
        |
        v
Tool Definition
        |
        +------> Argument Schema Validation
        |
        v
Tool Policy Gate
        |
        +-------------------+
        |                   |
       DENY                ALLOW
        |                   |
        v                   v
Reject                    Consume Budget
                            |
                            v
                      Deterministic Executor
                            |
                            v
                         Tool Result
```

The Policy Gate does not execute the tool itself.

## 4. State model

### 4.1 M1 deterministic state

`src/chainops_agent/state.py` defines the deterministic execution state.

Conceptually:

```text
address
threshold_wei
balance_wei
eligible
message
```

This state remains separate from M3 conversation state.

### 4.2 M3 conversation state

`src/chainops_agent/conversation_state.py` defines:

```python
class AgentConversationState(MessagesState, total=False):
    tool_call_count: int
```

`messages` is managed by LangGraph's message reducer.

`tool_call_count` is an execution-control field.

### 4.3 Tool-call budget semantics

The M3.3 design treats `tool_call_count` as the number of tool calls authorized for dispatch during the current agent run.

Conceptually:

```text
Initial state
tool_call_count = 0

Authorization 1
tool_call_count = 1

Authorization 2
tool_call_count = 2

Authorization 3
tool_call_count = 3

Authorization 4
DENY
```

The budget is consumed at authorization time.

A failed tool execution does not restore the budget.

This prevents repeated failing calls from creating unlimited attempts.

## 5. Module responsibilities

| Path | Responsibility |
|---|---|
| `src/chainops_agent/application.py` | Application entry point, Intent dispatch and stable result/error mapping |
| `src/chainops_agent/intent.py` | Trusted Pydantic Intent contract |
| `src/chainops_agent/intent_extractor.py` | Deterministic Intent extraction |
| `src/chainops_agent/llm_intent_extractor.py` | Ollama structured Intent extraction |
| `src/chainops_agent/conversation_state.py` | M3 conversation/message state |
| `src/chainops_agent/state.py` | M1 deterministic execution state |
| `src/chainops_agent/graph.py` | M1 LangGraph graph and RPC retry policy |
| `src/chainops_agent/nodes.py` | M1 deterministic execution nodes |
| `src/chainops_agent/routing.py` | M1 conditional routing |
| `src/chainops_agent/tools/evm.py` | Web3.py / Ethereum JSON-RPC boundary |
| `src/chainops_agent/tools/definitions.py` | Tool metadata, Pydantic schemas and deterministic executors |
| `src/chainops_agent/tools/registry.py` | Explicit registration and lookup of agent tools |
| `src/chainops_agent/tools/policy.py` | Tool authorization policy and policy decisions |
| `src/chainops_agent/errors.py` | Stable domain and infrastructure exceptions |
| `tests/unit/` | Deterministic isolated tests |
| `tests/integration/` | Real-component integration tests |

## 6. Tool Definition

`ToolDefinition` is an immutable description of one executable capability.

It contains:

```text
name
description
args_schema
executor
is_read_only
```

The current implementation uses Python 3.12 PEP 695 type-parameter syntax.

Conceptually:

```python
@dataclass(frozen=True)
class ToolDefinition[ArgsT: BaseModel, ResultT]:
    ...
```

The tool definition is responsible for argument validation before execution.

It does not decide whether execution is authorized.

## 7. Tool Registry

`ToolRegistry` is the explicit capability registry.

It provides:

```text
register()
get()
list_names()
list_tools()
invoke()
```

The Registry guarantees:

- duplicate names are rejected
- unknown names are rejected
- only explicitly registered tools can be resolved
- tool definitions remain separate from policy

The default registry currently contains only:

```text
get_eth_balance
```

## 8. Tool Policy Gate

The Policy Gate is intentionally separate from the Registry.

The distinction is:

```text
Registry:
"Does this capability exist?"

Policy:
"Is this capability allowed to execute now?"
```

The M3.3 policy model contains:

```text
allowed_tools
read_only_only
max_tool_calls
```

The default policy is expected to:

```text
allow  get_eth_balance
allow  read-only operations
deny   side-effecting operations
limit  authorized tool calls
```

The Policy Gate returns an immutable decision containing:

```text
ALLOW / DENY
tool name
reason
human-readable message
next tool call count
```

## 9. Argument validation versus policy validation

These are different checks.

### Schema validation

Responsible for:

- required fields
- data types
- address syntax
- unexpected fields

Implemented by the tool's Pydantic schema.

### Policy validation

Responsible for:

- allowlist
- read-only restrictions
- execution budget
- execution permission

Implemented by `ToolPolicyGate`.

The intended sequence is:

```text
Raw tool arguments
        ↓
Pydantic validation
        ↓
Tool Policy
        ↓
Executor
```

Invalid arguments should never reach the executor.

Denied policy decisions should never reach the executor.

## 10. Error boundaries

Known failures are normalized at the layer where they become meaningful.

| Layer | Examples | Contract |
|---|---|---|
| Intent | invalid model JSON, invalid `AgentIntent` | `IntentExtractionError` family |
| Application | clarification, unsupported intent | `AgentExecutionResult` |
| Tool Registry | duplicate/unknown tool | `DuplicateToolError`, `UnknownToolError` |
| Tool Schema | invalid arguments | Pydantic `ValidationError` |
| Policy | unauthorized tool, exhausted budget | Policy decision with `DENY` |
| RPC | timeout/connection failure | `RpcUnavailableError` |
| Input | invalid Ethereum address | `InvalidAddressError` |
| Unexpected programming error | bug, invariant violation | propagate for diagnosis |

The application does not catch all exceptions indiscriminately.

## 11. Retry boundaries

M1 RPC retry remains attached to the deterministic `get_balance` operation.

M2 model-output repair remains bounded inside the LLM extractor.

M3 tool policy is not a retry mechanism.

These domains remain separate:

```text
LLM output repair
        !=
Tool authorization
        !=
RPC retry
```

An LLM repair attempt must not automatically repeat a blockchain operation.

A policy denial must not be retried as a network failure.

An RPC retry must not cause the LLM to receive additional authority.

## 12. Security boundary

The following execution paths are prohibited:

```text
LLM → arbitrary Python function
LLM → direct RPC
LLM → private key
LLM → transaction signer
LLM → arbitrary module import
```

The intended path is:

```text
LLM
 ↓
Tool Proposal
 ↓
Schema Validation
 ↓
Tool Registry
 ↓
Policy Gate
 ↓
Deterministic Executor
 ↓
Web3 / RPC
```

The Policy Gate is an authorization boundary inside the application architecture.

It is not an OS sandbox or Python process isolation mechanism.

A malicious module with unrestricted access to the same Python process could bypass the Policy Gate by calling lower-level objects directly. The project's security model therefore depends on preserving the intended application call path.

## 13. Testing architecture

### Unit tests

Unit tests do not require Anvil or Ollama.

External interfaces are replaced with deterministic test doubles.

When mocking existing interfaces, use:

```python
create_autospec(...)
```

or:

```python
autospec=True
```

This prevents stale mocks from silently accepting incorrect production signatures.

### Integration tests

Anvil tests validate the actual Web3.py / RPC path.

Ollama tests validate the real local structured-output provider.

The M3.2 Registry integration test additionally verifies:

```text
Registry
 ↓
Tool Definition
 ↓
Executor
 ↓
Web3.py
 ↓
Anvil
```

M3.3 policy tests remain deterministic because the Policy Gate itself does not require external services.

## 14. Current supported operation

The only supported operation remains:

```text
get_eth_balance
```

The system can currently:

- parse wallet addresses
- parse ETH thresholds
- request clarification
- validate structured intents
- validate tool arguments
- resolve explicitly registered tools
- query native ETH balance
- compare balance against threshold

The system cannot yet:

- sign transactions
- send ETH
- swap tokens
- approve contracts
- manage private keys
- execute arbitrary tools
- autonomously transfer funds

## 15. M3 roadmap

### M3.1 — Conversation State

Completed.

- `MessagesState`
- message reducer behavior
- `tool_call_count`
- deterministic state tests

### M3.2 — Tool Definition & Registry

Completed.

- explicit tool definitions
- Pydantic tool schemas
- read-only metadata
- explicit registry
- duplicate registration handling
- unknown-tool handling
- Registry-to-Anvil integration

### M3.3 — Tool Policy Gate

In progress.

- explicit allowlist
- read-only policy
- tool-call budget
- immutable policy decisions
- denied execution path
- policy boundary tests

### M3.4 — LLM Tool Calling

Planned.

- Ollama tool declarations
- model-generated tool calls
- controlled tool dispatch
- `ToolMessage`
- policy-gated execution

### M3.5 — Agent Loop

Planned.

- tool selection
- repeated calls
- termination conditions
- execution budget integration
- loop failure handling

### M3.6 — Human-in-the-loop

Planned.

- interrupt
- approval state
- resume semantics
- approval policy

## 16. Milestone history

| Milestone | Commit | Status |
|---|---|---|
| M1 | `a6db960` | Completed |
| M2.3 | `a2eaa3c` | Completed |
| M2.4 | `aac29ed` | Completed |
| M3.1 | `5b31e01` | Completed |
| M3.2 | `67c30b5` | Completed |
| M3.3 | — | In progress |

## 17. Design conclusion

The architecture intentionally separates:

```text
Capability
    ↓
Tool Registry

Data validity
    ↓
Pydantic Schema

Authorization
    ↓
Policy Gate

Execution
    ↓
Deterministic Executor
```

This separation is more important than any individual implementation detail.

The next milestone will connect Ollama tool calling to these boundaries without allowing the LLM to bypass them.