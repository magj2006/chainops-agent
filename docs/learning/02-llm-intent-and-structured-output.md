# 02 — LLM Intent & Structured Output

> Milestone: M2 — Natural Language Intent & Structured LLM Output
> Status: Completed
> Project: ChainOps Agent
> Model: Ollama / Qwen3.5 9B

## 1. Objectives

M2 adds natural-language understanding without allowing the LLM to directly execute blockchain operations.

The milestone establishes:

- a Pydantic `AgentIntent` contract
- deterministic intent extraction for a baseline implementation
- an application adapter between Intent and M1 execution
- exact ETH→Wei conversion
- autospec-based interface protection in tests
- Ollama native structured output
- JSON Schema constrained model output
- Pydantic validation after model output
- bounded JSON/Intent repair
- clarification handling
- real Ollama and Anvil integration tests

## 2. Security boundary

M2 deliberately separates understanding from execution:

```text
Natural Language
      ↓
Intent Extractor
      ↓
AgentIntent
      ↓
Pydantic Validation
      ↓
Application Policy
      ↓
M1 Deterministic Execution
      ↓
Web3 / RPC
```

The LLM does not receive a Web3 tool and cannot directly call RPC.

## 3. AgentIntent contract

`src/chainops_agent/intent.py` defines the trusted structured contract.

Conceptually:

```python
class AgentIntent(BaseModel):
    intent: Literal["get_eth_balance"]
    address: str | None
    threshold_eth: str
    needs_clarification: bool
```

The model uses:

- `extra="forbid"`
- strict validation
- immutable instances
- Ethereum address pattern validation
- maximum 18 decimal places for `threshold_eth`
- cross-field validation requiring an address whenever execution is allowed

A missing or ambiguous address is represented as `None`, not as a fake zero address.

## 4. Deterministic extractor

`DeterministicIntentExtractor` provides a transparent baseline before LLM inference.

It handles:

- exactly one unambiguous Ethereum address
- optional threshold
- threshold precision limits
- clarification when required
- preservation of valid fields when another field is ambiguous

This implementation is useful for deterministic tests and as a fallback/reference implementation.

## 5. Application adapter

`run_intent()` accepts only a validated `AgentIntent` and maps it into the existing M1 function:

```text
AgentIntent
    ↓
threshold_eth
    ↓
Decimal
    ↓
threshold_wei
    ↓
run_balance_check(address, threshold_wei)
```

For example:

```text
0.25 ETH
→ 250000000000000000 Wei
```

No binary floating-point arithmetic is used.

## 6. Mock interface contract

A test double should not silently drift away from the real production interface.

The tests therefore use `create_autospec()` against the real `run_balance_check()` function.

This protects against mistakes such as calling:

```python
run_balance_check(threshold_eth=...)
```

when the real interface requires:

```python
run_balance_check(threshold_wei=...)
```

The project rule is:

> Prefer `create_autospec()` or `autospec=True` when mocking an existing real interface.

## 7. Ollama structured output

M2.4 uses the native Ollama `/api/chat` endpoint.

The Pydantic schema is generated directly:

```python
AgentIntent.model_json_schema()
```

and passed as the Ollama `format` schema.

The application then validates the model response again:

```text
Ollama JSON
   ↓
json.loads()
   ↓
AgentIntent.model_validate(...)
```

This creates two validation layers:

1. model-side structured output constraint
2. application-side Pydantic validation

Structured output is therefore treated as a formatting aid and model constraint, not as a trust boundary.

## 8. Current Ollama configuration

The real integration test uses:

```text
Base URL: http://localhost:11434
Model: qwen3.5:9b
Temperature: 0
Think: false
```

The model has been verified to produce valid structured intent data for the current supported operation.

## 9. Repair behavior

Model output is not blindly accepted.

The extractor distinguishes:

- Ollama unavailable
- HTTP/API error
- malformed Ollama response
- invalid JSON content
- JSON that fails `AgentIntent` validation

Only invalid model content is eligible for a bounded repair attempt.

The repair loop is finite. A persistent invalid result raises an explicit intent-extraction error rather than silently proceeding.

## 10. Error model

| Error | Meaning |
|---|---|
| `OllamaUnavailableError` | Local Ollama service unavailable |
| `OllamaAPIError` | Ollama returned an HTTP/API error |
| `OllamaResponseError` | API response shape was invalid |
| `InvalidModelJSONError` | Model content was not valid JSON |
| `InvalidAgentIntentError` | JSON failed Pydantic validation |

The Application Layer converts known intent-extraction errors into stable `AgentExecutionResult` values and lets unexpected programming errors propagate.

## 11. Test strategy

### Unit tests

M2 final Unit Test coverage includes:

- AgentIntent field validation
- cross-field clarification validation
- immutability
- address extraction
- multiple-address ambiguity
- threshold precision
- ETH→Wei conversion
- application dispatch
- autospec interface enforcement
- Ollama API response handling
- malformed JSON
- Pydantic validation failure
- bounded repair
- connection failure
- HTTP failure
- empty request behavior

Final M2 unit validation:

```text
39 passed
```

### Anvil integration

The existing M1 integration suite remained green:

```text
3 passed
```

### Real Ollama integration

Using Qwen3.5 9B:

```text
3 passed
```

The integration tests cover:

1. complete address + threshold extraction
2. missing-address clarification
3. LLM → Application → LangGraph → Anvil execution

## 12. Complete M2 runtime path

```text
User request
     ↓
Ollama / Deterministic Extractor
     ↓
AgentIntent
     ↓
Pydantic validation
     ↓
Application policy
     ↓
run_balance_check
     ↓
LangGraph
     ↓
Web3.py
     ↓
Anvil / Ethereum JSON-RPC
```

## 13. Engineering conclusions

1. LLM structured output does not replace application validation.
2. A Pydantic model can serve as the trusted boundary between model output and execution code.
3. Monetary values must remain decimal strings until exact conversion to integer Wei.
4. Model repair must be bounded and must not accidentally repeat side-effecting operations.
5. Tool execution must remain outside the LLM layer.
6. Mock interfaces should be constrained with autospec to prevent contract drift.
7. Known operational errors should be normalized; unexpected programming errors should remain visible.

## 14. Git milestones

```text
a2eaa3c — feat: integrate validated intents with balance application
aac29ed — feat: add Ollama structured intent extraction
```

## 15. M3 handoff

M2 intentionally stops before LLM tool calling.

The next milestone adds:

- conversation/message state
- explicit tool registry
- tool policy gate
- Ollama tool calls
- `ToolMessage` result flow
- bounded agent loops
- execution budgets

The M2 security boundary remains the foundation for all of those features.
