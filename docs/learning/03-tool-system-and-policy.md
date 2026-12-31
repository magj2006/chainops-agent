# 03 — M3 Tool System and Policy

> Milestone: M3 — Agent Orchestration & Tool Calling  
> Status: In Progress  
> Project: ChainOps Agent  
> Python: 3.12+  
> Agent orchestration: LangGraph  
> LLM: Ollama / Qwen3.5 9B  
> Blockchain client: Web3.py  
> Local EVM: Foundry Anvil

---

## 1. M3 Objective

M3 introduces the execution infrastructure required for a real agent loop.

M1 established deterministic Web3 execution.

M2 established natural-language intent extraction and structured LLM output.

M3 adds the missing layer between an LLM proposal and deterministic execution:

```text
Conversation State
        ↓
LLM
        ↓
Tool Call Proposal
        ↓
Policy Validation
        ↓
Explicit Tool Registry
        ↓
Deterministic Tool Execution
        ↓
Tool Result
        ↓
Conversation State
        ↓
LLM
```

The central rule remains:

> The LLM may propose an action, but application code decides whether that action can execute.

M3 therefore focuses on controlled tool calling rather than unrestricted model autonomy.

---

# 2. Why M3 Exists

M2 intentionally stops before tool calling.

The model can produce:

```text
AgentIntent
```

but it cannot produce and execute an arbitrary Python function call.

That separation is useful for understanding intent, but it is insufficient for a general-purpose agent.

A real agent needs:

- persistent conversation messages
- explicit tool definitions
- tool argument schemas
- tool discovery through an application-controlled registry
- execution authorization
- execution budgets
- eventual tool-call loops
- termination conditions

M3 introduces these capabilities incrementally.

---

# 3. M3 Architecture

The target architecture is:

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
Tool Definition
  ↓
Argument Validation
  ↓
Deterministic Executor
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

The important boundaries are:

```text
Registry
    = Does this tool exist?

Schema
    = Are these arguments valid?

Policy
    = Is this execution authorized?

Executor
    = Perform the deterministic operation
```

These responsibilities must remain separate.

---

# 4. M3.1 — Conversation State

## 4.1 Objective

M3.1 introduces conversation state without modifying the deterministic M1 state contract.

M1 uses a state model designed for one deterministic balance workflow.

M3 instead needs a message-oriented state because an agent must remember:

- user messages
- assistant messages
- tool calls
- tool results

Therefore M3 introduces:

```python
class AgentConversationState(MessagesState, total=False):
    tool_call_count: int
```

---

## 4.2 LangGraph MessagesState

`MessagesState` provides the `messages` channel and LangGraph message reducer behavior.

Conceptually:

```text
Existing messages
       +
New message
       ↓
Reduced message history
```

The reducer also handles replacement of messages with the same message ID.

This matters when an agent loop produces a series of assistant and tool messages.

---

## 4.3 Tool Call Counter

M3 also introduces:

```text
tool_call_count
```

The counter is an execution-budget control.

The intended meaning is:

> Number of tool calls authorized for dispatch during the current agent run.

It is not a historical lifetime counter.

The counter must not be allowed to grow without a bound because a model can repeatedly request tools.

---

## 4.4 Tests

M3.1 tests verify:

- the state contains `messages`
- the state contains `tool_call_count`
- new messages are appended
- messages with the same ID are replaced rather than duplicated

These tests validate LangGraph state semantics rather than blockchain behavior.

---

## 4.5 Git checkpoint

```text
5b31e01 — feat: add agent conversation state
```

M3.1 is completed.

---

# 5. M3.2 — Tool Definition & Registry

## 5.1 Objective

M3.2 introduces an explicit tool system.

The LLM must never receive arbitrary Python callables.

Instead, every executable capability is represented by an explicit:

```text
ToolDefinition
```

and registered in:

```text
ToolRegistry
```

---

## 5.2 ToolDefinition

The current tool definition contains:

```text
name
description
args_schema
executor
is_read_only
```

The definition describes both the model-visible contract and the deterministic implementation.

Conceptually:

```text
ToolDefinition
    ├── Name
    ├── Description
    ├── Argument Schema
    ├── Executor
    └── Read-only Metadata
```

The object is immutable.

This prevents runtime code from silently changing a tool's contract after registration.

---

## 5.3 Tool Arguments

The current balance tool defines:

```python
class GetEthBalanceInput(BaseModel):
    address: str
```

The Pydantic schema enforces:

- required address
- string type
- Ethereum address shape
- valid Ethereum address
- no unexpected fields

For example:

```text
{
    "address": "0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266"
}
```

is valid.

While:

```text
{
    "address": "...",
    "private_key": "..."
}
```

is rejected because extra fields are forbidden.

---

## 5.4 Tool Executor

The executor reuses the existing deterministic EVM boundary:

```text
ToolDefinition
      ↓
_execute_get_eth_balance()
      ↓
tools/evm.py
      ↓
Web3.py
      ↓
Ethereum JSON-RPC
```

M3 does not introduce another RPC implementation.

The existing M1 EVM boundary remains the single source of truth for RPC access.

---

## 5.5 Current Registered Tool

The current registry contains:

| Property | Value |
|---|---|
| Tool | `get_eth_balance` |
| Input | `GetEthBalanceInput` |
| Output | integer Wei |
| Read-only | `True` |
| RPC boundary | `tools/evm.py` |

No transaction tool is registered.

---

## 5.6 Tool Registry

`ToolRegistry` provides:

```python
register()
get()
list_names()
list_tools()
invoke()
```

The registry is intentionally explicit.

A tool becomes executable only after application code registers it.

This prevents a model from inventing arbitrary Python functions.

---

## 5.7 Duplicate and Unknown Tools

The registry rejects duplicate names:

```text
get_eth_balance
      +
get_eth_balance
      ↓
DuplicateToolError
```

Unknown tools are also rejected:

```text
unknown_tool
      ↓
UnknownToolError
```

This makes the registry an explicit capability boundary.

---

## 5.8 Why Repeated Default Registry Construction Is Safe

The default factory creates a new registry:

```python
build_default_tool_registry()
```

Each invocation creates:

```text
new ToolRegistry
    ↓
new internal dictionary
    ↓
register get_eth_balance
```

Therefore this is valid:

```python
registry_a = build_default_tool_registry()
registry_b = build_default_tool_registry()
```

A duplicate-registration error only occurs when the same tool is registered twice inside the same registry instance.

For example:

```python
registry = build_default_tool_registry()
registry.register(GET_ETH_BALANCE_TOOL)
```

raises `DuplicateToolError`.

---

## 5.9 Validation Boundary

The execution path is currently:

```text
Tool name
   ↓
Registry lookup
   ↓
Tool definition
   ↓
Pydantic argument validation
   ↓
Executor
```

Argument validation occurs before the Web3 executor is called.

Therefore:

```text
Invalid arguments
      ↓
Pydantic validation error
      ↓
No RPC execution
```

---

## 5.10 Read-only Metadata

`is_read_only` is deliberately metadata at this stage.

It does not itself authorize execution.

For example:

```text
is_read_only = True
```

does not mean:

```text
the tool is always executable
```

The next layer is the Tool Policy Gate.

---

## 5.11 Tests

M3.2 unit tests cover:

- default registry contents
- duplicate registration
- unknown tool lookup
- unknown tool invocation
- valid tool invocation
- missing arguments
- invalid addresses
- invalid hex
- unexpected fields
- incorrect argument types
- immutable validated inputs

Anvil integration validates:

```text
ToolRegistry
    ↓
get_eth_balance
    ↓
Web3.py
    ↓
Anvil
```

---

## 5.12 Git checkpoint

```text
67c30b5 — feat: add explicit tool registry
```

M3.2 is completed.

---

# 6. M3.3 — Tool Policy Gate

## 6.1 Objective

M3.2 answers:

> Does the tool exist, and are its arguments valid?

M3.3 answers:

> Is this tool execution authorized?

These are different questions.

The intended separation is:

```text
Tool Registry
    ↓
Existence

Pydantic Schema
    ↓
Argument validity

Tool Policy Gate
    ↓
Execution authorization

Tool Executor
    ↓
Actual operation
```

---

## 6.2 Default Policy

The initial policy is intentionally restrictive.

```text
allowed_tools = {"get_eth_balance"}
read_only_only = True
max_tool_calls = 3
```

Therefore:

- only explicitly allowlisted tools may execute
- side-effecting tools are rejected
- an agent run can consume at most three tool-call authorizations

---

## 6.3 Allowlist

The policy contains an explicit tool allowlist.

Example:

```text
requested tool:
get_eth_balance

allowlist:
{get_eth_balance}

result:
ALLOW
```

For an unknown or disallowed capability:

```text
requested tool:
send_eth

allowlist:
{get_eth_balance}

result:
DENY
```

The model cannot add a tool to its own allowlist.

---

## 6.4 Read-only Policy

The current system permits only read-only tools.

The distinction is important:

```text
Read-only:
get_eth_balance

Potentially side-effecting:
send_eth
approve_token
swap_token
stake
unstake
```

A side-effecting tool must eventually have a stronger authorization path.

The initial M3 policy therefore rejects non-read-only tools.

---

## 6.5 Tool-call Budget

The execution budget protects the system against an uncontrolled agent loop.

With:

```text
max_tool_calls = 3
```

the state transitions are:

```text
0 → ALLOW → 1
1 → ALLOW → 2
2 → ALLOW → 3
3 → DENY  → 3
```

The important rule is:

> The budget is consumed when execution is authorized, before the tool executes.

Therefore a failing tool call does not refund the authorization.

This prevents:

```text
tool failure
    ↓
counter reset
    ↓
retry forever
```

---

## 6.6 Policy Decision

The policy layer returns a structured decision rather than executing the tool itself.

A decision contains:

```text
status
tool_name
reason
message
next_tool_call_count
```

Possible status:

```text
ALLOW
DENY
```

Example:

```text
ALLOW
reason = ALLOWED
next_tool_call_count = 1
```

Or:

```text
DENY
reason = TOOL_CALL_LIMIT_EXCEEDED
next_tool_call_count = 3
```

---

## 6.7 Policy Evaluation Order

The intended evaluation order is:

```text
1. Validate tool object
        ↓
2. Validate tool-call counter
        ↓
3. Check tool allowlist
        ↓
4. Check read-only requirement
        ↓
5. Check execution budget
        ↓
6. ALLOW
```

A denied request does not consume the execution budget.

---

## 6.8 Registry vs Policy

The distinction must remain explicit.

### Registry

Answers:

```text
What tools exist?
```

### Policy

Answers:

```text
Which existing tools may execute?
```

For example:

```text
Registry:
{get_eth_balance, send_eth}

Policy:
allowed_tools = {get_eth_balance}
```

The registry may contain a tool that the current policy does not authorize.

This is intentional.

---

## 6.9 Policy Does Not Execute

The Policy Gate must never call the executor.

Correct:

```text
Policy
  ↓
Decision
  ↓
Application
  ↓
Executor
```

Incorrect:

```text
Policy
  ↓
Executor
```

This separation keeps authorization logic deterministic and testable.

---

## 6.10 Invalid Counter Values

The policy treats invalid counters as denial rather than trying to repair them.

Invalid examples include:

```text
-1
True
False
1.5
"1"
None
```

A corrupted execution counter should not result in accidental authorization.

---

## 6.11 Security Limitation

The Tool Policy Gate is an application-level authorization mechanism.

It is not:

- a process sandbox
- a container isolation boundary
- an operating-system security boundary
- a private-key security mechanism
- a transaction approval system

It controls what the ChainOps application intentionally dispatches.

Stronger controls will be required before introducing transaction signing or asset-moving tools.

---

## 6.12 Tests

M3.3 policy tests should cover:

- default policy allows `get_eth_balance`
- non-allowlisted tool is denied
- side-effecting tool is denied
- exhausted budget is denied
- budget transitions `0 → 1 → 2 → 3`
- budget does not increase on denial
- invalid counters are denied
- invalid policy configuration is rejected
- policy decisions are immutable
- allowlist is immutable after construction

M3.3 does not require an RPC integration test because the policy itself has no external dependency.

---

# 7. M3.4 — LLM Tool Calling

M3.4 will connect the tool system to Ollama.

The expected flow is:

```text
User
  ↓
Conversation State
  ↓
Ollama
  ↓
Assistant message
  ↓
tool_calls
  ↓
Application
  ↓
Policy Gate
  ↓
Tool Registry
  ↓
Tool
  ↓
ToolMessage
  ↓
Conversation State
```

The LLM will receive explicit tool declarations rather than arbitrary Python functions.

---

# 8. M3.5 — Agent Loop

M3.5 introduces repeated tool-call execution.

The loop will conceptually be:

```text
LLM
 ↓
Tool Call?
 ├── No → Final response
 │
 └── Yes
      ↓
   Policy
      ↓
   Tool
      ↓
 Tool Result
      ↓
   LLM again
```

The loop must terminate under explicit conditions.

At minimum:

- no more tool call
- execution budget exhausted
- policy denial
- unrecoverable execution error

The model must never determine its own unlimited execution budget.

---

# 9. M3.6 — Human-in-the-loop

Human approval will be introduced before side-effecting operations.

The expected future structure is:

```text
LLM Proposal
     ↓
Policy
     ↓
Approval Required?
     ├── No → Execute
     │
     └── Yes
          ↓
      Human Approval
          ↓
        Execute
```

This becomes especially important when transaction signing is introduced.

---

# 10. M3 Security Boundary

M3 establishes the following security boundary:

```text
LLM
 ↓
Proposal
 ↓
Structured representation
 ↓
Schema validation
 ↓
Policy validation
 ↓
Explicit tool registry
 ↓
Deterministic executor
 ↓
Web3 / RPC
```

The following paths remain prohibited:

```text
LLM → arbitrary Python
LLM → direct RPC
LLM → private key
LLM → signer
LLM → arbitrary transaction
```

---

# 11. M3 Testing Strategy

M3 maintains three test layers.

### Unit tests

Validate:

- state reducers
- tool definitions
- schemas
- registry behavior
- policy decisions
- execution budgets

These tests should remain deterministic and fast.

### Anvil integration tests

Validate real deterministic execution:

```text
Registry
 ↓
Tool
 ↓
Web3.py
 ↓
Anvil
```

### Ollama integration tests

Validate:

```text
Ollama
 ↓
Tool call proposal
 ↓
Application
 ↓
Tool execution
```

These remain opt-in because they require a running local Ollama service and model.

---

# 12. M3 Engineering Conclusions

M3 establishes four independent execution boundaries:

```text
Conversation State
    ↓
Tool Definition
    ↓
Tool Registry
    ↓
Policy Gate
```

The important design decisions are:

1. Tools are explicit capabilities.
2. Tool arguments are validated before execution.
3. Registry membership does not imply authorization.
4. Read-only and side-effecting tools require different policies.
5. Execution budgets belong to application control, not the LLM.
6. Policy decides; executors execute.
7. The deterministic M1 RPC boundary remains unchanged.
8. LLM-generated proposals are never treated as trusted execution commands.

---

# 13. M3 Git Checkpoints

Completed:

```text
5b31e01 — feat: add agent conversation state
67c30b5 — feat: add explicit tool registry
```

Future checkpoints:

```text
M3.3 — Tool Policy Gate
M3.4 — LLM Tool Calling
M3.5 — Agent Loop
M3.6 — Human-in-the-loop
```

The actual commit SHA should be recorded after each sub-stage is validated.

---

# 14. M3 Handoff

After M3 is complete, ChainOps Agent should have a controlled read-only agent runtime:

```text
Natural Language
      ↓
LLM
      ↓
Tool Call Proposal
      ↓
Schema Validation
      ↓
Policy Gate
      ↓
Tool Registry
      ↓
Deterministic Execution
      ↓
Tool Result
      ↓
LLM
```

Only after this boundary is stable should the project move toward transaction signing, wallet control or asset-moving operations.