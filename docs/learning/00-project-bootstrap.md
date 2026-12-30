# 00 — Project Bootstrap

## Goal

建立一个可复现、可测试、可版本管理的 Python Web3 Agent 工程。

## Environment

- Python: 3.12
- Package manager: uv
- Version control: Git
- Test framework: pytest
- Linter: Ruff

## Why uv?

uv is used to manage:

- Python versions
- Virtual environments
- Project dependencies
- Lock files
- Project execution

## Why Python 3.12?

The Agent project is intentionally separated from other Python projects,
such as the existing NautilusTrader environment.

This prevents dependency conflicts and keeps the Agent project reproducible.

## Project Structure

```text
src/
    chainops_agent/

tests/
    unit/

docs/
    architecture/
    learning/
    experiments/
