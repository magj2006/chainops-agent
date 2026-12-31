# 03 — Tool Definition & Registry

> Milestone: M3.2 — Tool Definition & Registry
> Project: ChainOps Agent
> Status: Completed

## 1. Objective

M3.2 establishes an explicit and deterministic tool registration layer.

The LLM does not receive arbitrary Python functions. Tools must be
explicitly defined and registered by application code.

## 2. Architecture

User / Agent Proposal
        ↓
Tool Registry
        ↓
Tool Definition
        ↓
Pydantic Input Validation
        ↓
Deterministic Executor
        ↓
EVM Integration
        ↓
Web3.py / RPC

## 3. Tool Definition

`ToolDefinition` describes:

- name
- description
- args_schema
- executor
- is_read_only

It also validates untrusted arguments before invoking the executor.

## 4. Current Registered Tool

| Field | Value |
|---|---|
| Name | get_eth_balance |
| Arguments | address |
| Input schema | GetEthBalanceInput |
| Output | integer Wei |
| Read only | True |

The tool reuses the existing `tools/evm.py` implementation.

No additional RPC implementation is introduced.

## 5. Tool Registry

`ToolRegistry` provides:

- register()
- get()
- list_names()
- list_tools()
- invoke()

Duplicate tool registration and unknown tool lookup raise explicit errors.

Only explicitly registered tools are available.

## 6. Input Validation

Pydantic validates:

- address format
- address type
- required fields
- unexpected fields

Invalid arguments are rejected before the Web3 executor is called.

## 7. Security Boundary

The registry is an explicit capability list, not a complete authorization
system.

`is_read_only` is metadata for the next milestone.

M3.2 does not yet implement:
- policy evaluation
- execution permissions
- execution budgets
- LLM tool calling
- transaction signing

## 8. Tests

Unit tests cover registration, lookup, duplicate registration,
unknown tools, argument validation, immutable arguments and executor calls.

Anvil integration validates the complete registry-to-RPC call path.

## 9. Engineering Conclusions

1. Tools must be explicitly registered.
2. The registry must not discover arbitrary Python functions.
3. Tool arguments must pass schema validation before execution.
4. The existing EVM implementation remains the single RPC boundary.
5. Registry metadata does not replace the Policy Gate.

## 10. Git Checkpoint

[Add the actual M3.2 commit SHA after validation.]