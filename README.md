# ChainOps Agent

**A Hands-on Web3 AI Agent Engineering Project**

ChainOps Agent 是一个从零构建的 Web3 AI Agent 工程项目。

项目以 Python 为主要开发语言，围绕 LangGraph、EVM、Solidity 和 AI Agent 展开，通过真实编码、自动化测试、故障注入和架构迭代，逐步构建一个具备链上数据读取、协议研究、风险分析和交易规划能力的 Web3 Agent。

本项目不仅关注功能实现，也关注底层原理、工程架构、可靠性和安全性。

---

## 1. Project Objectives

项目的长期目标是构建一个能够理解用户意图、访问区块链、分析协议数据、生成交易计划并在安全控制下执行操作的 Web3 Agent。

核心设计目标：

- **Understand:** 理解用户的自然语言意图。
- **Research:** 查询区块链数据、协议文档和治理信息。
- **Analyze:** 分析链上数据及协议风险。
- **Plan:** 生成结构化的操作计划。
- **Simulate:** 模拟交易并检查执行结果。
- **Control:** 通过权限策略和人工审批控制高风险操作。
- **Execute:** 在明确授权后执行链上操作。

项目采用逐步演进的方式开发，不在初期引入不必要的复杂性。

## 2. Current Status

### Completed Milestones

| Milestone | Description | Status |
|---|---|---|
| M0 | Project Bootstrap | Completed |
| M1 | Deterministic Web3 Agent | Implementation and tests completed |

### Current Capabilities

目前已经实现：

- Python 项目与依赖管理（uv）。
- LangGraph Graph API。
- Agent State（状态管理）。
- Node（节点执行）。
- Edge（节点连接）。
- Conditional Edge（条件路由）。
- EVM RPC 连接。
- ETH Balance 查询。
- Wei / ETH 精度处理。
- Application Layer（应用层）。
- RPC 异常分类。
- LangGraph RetryPolicy（重试策略）。
- Unit Testing（单元测试）。
- Integration Testing（集成测试）。
- Logging（日志记录）。
- CLI（命令行接口）。

**当前版本是一个确定性 Web3 Workflow，还不是具备 LLM 自主决策能力的完整 AI Agent。**

### Current Test Results

| Test Suite | Results |
|---|---:|
| Unit Tests | 10 Passed |
| Integration Tests | 3 Passed |
| Ruff | Passed |
| Git Diff Check | Passed |

测试结果以最近一次实际运行记录为准。

---

## 3. Technology Stack

| Technology | Purpose |
|---|---|
| Python 3.12 | Main programming language |
| uv | Python version and dependency management |
| LangGraph | Agent workflow orchestration |
| web3.py | Ethereum / EVM interaction |
| Foundry / Anvil | Local EVM development environment |
| pytest | Automated testing |
| Ruff | Linting and code quality |
| Git | Version control |
| Pydantic | Planned data validation |

### Why These Technologies?

**Python**

作为 Agent、AI、区块链数据处理和应用层开发的主要语言。

**uv**

负责 Python 环境、项目依赖、虚拟环境和 Lockfile 管理。

**LangGraph**

用于构建有状态工作流，提供 State、Node、Edge、Conditional Routing 和 Retry 等机制。

**web3.py**

负责通过 Ethereum JSON-RPC 与 EVM 兼容链交互。

**Anvil**

提供本地 Ethereum 开发节点，后续也用于 Mainnet Fork、交易模拟和合约测试。

**pytest**

用于单元测试、集成测试及后续安全测试。

---

## 4. Architecture

### Current Architecture

目前的系统采用分层设计：

```text
                  User / CLI
                      |
                      v
                Application Layer
                      |
                      v
                  LangGraph
                      |
          +-----------+-----------+
          |                       |
          v                       v
     State / Nodes           Conditional Routing
          |
          v
     Blockchain Tool
          |
          v
       web3.py
          |
          v
      JSON-RPC
          |
          v
        Anvil
          |
          v
         EVM
```

### Module Responsibilities

| Module | Responsibility |
|---|---|
| CLI | 用户输入和结果展示 |
| Application | 应用执行及异常转换 |
| Graph | 工作流定义和编排 |
| State | 工作流共享状态定义 |
| Nodes | 节点业务逻辑 |
| Routing | 条件路由 |
| Tools | 外部能力封装 |
| Errors | 应用层异常定义 |

### Current Workflow

```mermaid
flowchart TD
    START([START]) --> GB[get_balance]
    GB --> CB[check_balance]
    CB -->|eligible| E[eligible_node]
    CB -->|insufficient| I[insufficient_node]
    E --> END([END])
    I --> END
```

执行过程：

1. 接收用户提供的钱包地址和余额阈值。
2. 查询对应地址的 ETH 余额。
3. 将链上数据传递给 Agent State。
4. 比较当前余额和用户设定的阈值。
5. 根据判断结果进入不同的 Node。
6. 返回最终执行结果。

---

## 5. Project Structure

```text
chainops-agent/
│
├── README.md
├── pyproject.toml
├── uv.lock
├── .python-version
├── .gitignore
│
├── src/
│   └── chainops_agent/
│       │
│       ├── __init__.py
│       ├── main.py
│       ├── application.py
│       ├── errors.py
│       ├── state.py
│       ├── nodes.py
│       ├── routing.py
│       ├── graph.py
│       │
│       └── tools/
│           └── evm.py
│
├── scripts/
│   ├── check_chain.py
│   └── visualize_graph.py
│
├── tests/
│   ├── unit/
│   │   ├── test_smoke.py
│   │   ├── test_graph.py
│   │   └── test_application.py
│   │
│   └── integration/
│       └── test_anvil.py
│
└── docs/
    ├── architecture/
    ├── learning/
    └── experiments/
```

### Directory Responsibilities

**src/chainops_agent/**

项目的主要源代码。

**tools/**

封装外部工具，例如 EVM RPC、合约查询和后续 API 接口。

**scripts/**

用于开发、调试和实验的独立脚本。

**tests/unit/**

不依赖真实外部服务的单元测试。

**tests/integration/**

验证真实组件之间协作的集成测试。

**docs/**

存放架构设计、学习记录和故障实验记录。

---

## 6. Development Environment

### Requirements

- macOS / Linux
- Python 3.12+
- uv
- Git
- Foundry

### Install uv

macOS:

```bash
brew install uv
```

检查：

```bash
uv --version
```

### Install Foundry

```bash
curl -L https://foundry.paradigm.xyz | bash
foundryup
```

检查：

```bash
anvil --version
forge --version
cast --version
```

### Clone / Initialize Project

```bash
git clone <repository-url>
cd chainops-agent
```

如果是第一次初始化本地工程：

```bash
uv sync
```

uv 会根据 `pyproject.toml` 和 `uv.lock` 创建虚拟环境并同步依赖。

检查 Python：

```bash
uv run python --version
```

---

## 7. Run Locally

### Step 1: Start Anvil

打开第一个终端：

```bash
anvil
```

默认 RPC：

```text
http://127.0.0.1:8545
```

默认 Chain ID：

```text
31337
```

Anvil 会生成本地测试账户，并预置测试 ETH。

注意：Anvil 默认私钥是公开的，只能用于本地开发和测试，不能用于真实资金账户。

### Step 2: Check RPC

打开另一个终端：

```bash
cast block-number \
  --rpc-url http://127.0.0.1:8545
```

检查 Chain ID：

```bash
cast chain-id \
  --rpc-url http://127.0.0.1:8545
```

检查账户余额：

```bash
cast balance \
  0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266 \
  --rpc-url http://127.0.0.1:8545
```

### Step 3: Run Agent

查询账户余额：

```bash
uv run chainops-agent \
  --address 0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266 \
  --threshold-eth 5000
```

预期结果：

```text
=== ChainOps Agent ===

Address:       0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266
Balance:       10000 ETH
Balance Wei:   10000000000000000000000
Threshold:     5000 ETH
Eligible:      True

Message: Balance check passed.
The wallet meets the required balance threshold.
```

### Step 4: Enable Debug Logging

```bash
uv run chainops-agent \
  --address 0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266 \
  --threshold-eth 5000 \
  --verbose
```

Verbose 模式会输出执行过程中的调试日志。

---

## 8. Error Handling and Retry

目前已经实现基础的 RPC 故障处理。

### Error Classification

| Error | Handling |
|---|---|
| InvalidAddressError | 不重试，返回 INVALID_ADDRESS |
| RpcUnavailableError | 使用 LangGraph RetryPolicy |
| Unexpected Error | 向上传播，不隐藏程序错误 |

### Retry Configuration

当前 `get_balance` Node 使用：

```python
RetryPolicy(
    max_attempts=3,
    initial_interval=0.2,
    backoff_factor=2.0,
    max_interval=1.0,
    jitter=False,
    retry_on=RpcUnavailableError,
)
```

其中：

- `max_attempts`: 最多尝试 3 次，包含首次执行。
- `initial_interval`: 首次重试等待 0.2 秒。
- `backoff_factor`: 退避时间按倍数增长。
- `max_interval`: 最大等待 1 秒。
- `jitter`: 当前关闭随机等待。
- `retry_on`: 只对指定 RPC 异常重试。

web3.py HTTPProvider 的自动重试目前关闭，由 LangGraph 统一管理重试策略。

### Expected Error Output

RPC 不可用：

```text
Error [RPC_UNAVAILABLE]:
Blockchain RPC is currently unavailable.
Please retry later.
```

无效地址：

```text
Error [INVALID_ADDRESS]:
The provided Ethereum address is invalid.
```

---

## 9. Testing

项目采用 Unit Test 和 Integration Test 两层测试体系。

### Unit Tests

默认执行：

```bash
uv run pytest -v
```

默认测试目录：

```text
tests/unit/
```

当前测试覆盖：

- ETH 余额条件判断。
- 等于阈值的边界行为。
- 高于或低于阈值的判断。
- Conditional Edge 路由。
- RPC 临时失败后的重试。
- 非重试异常处理。
- Retry Exhaustion（重试耗尽）。
- Application Layer 异常转换。
- 意外程序异常传播。

单元测试使用 Mock 隔离 RPC，不依赖真实 Anvil。

### Integration Tests

确保 Anvil 已启动：

```bash
anvil
```

运行：

```bash
uv run pytest tests/integration -v
```

当前集成测试覆盖：

- web3.py 是否能够连接 Anvil。
- Chain ID 是否符合预期。
- 是否能够读取真实账户余额。
- LangGraph 是否能完成真实 RPC 调用。

### Code Quality

运行 Ruff：

```bash
uv run ruff check .
```

自动修复可修正的问题：

```bash
uv run ruff check --fix .
```

检查 Git Diff 格式：

```bash
git diff --check
```

---

## 10. Development Workflow

本项目使用 Git 管理所有开发过程。

### Branch

当前使用：

```text
main
```

作为稳定开发分支。

### Commit Convention

遵循 Conventional Commits：

| Prefix | Usage |
|---|---|
| feat | 新功能 |
| fix | Bug 修复 |
| refactor | 代码重构 |
| test | 测试 |
| docs | 文档 |
| chore | 工程配置 |
| security | 安全相关调整 |

### Milestone Workflow

每一个明确的开发阶段都需要完成：

1. Design：技术设计。
2. Implementation：代码实现。
3. Testing：自动化测试。
4. Experiment：实际运行及故障实验。
5. Documentation：更新学习文档。
6. Review：代码审查。
7. Commit：独立 Git 提交。

一个阶段只形成一个完整的 Milestone Commit，方便回滚和追踪开发历史。

### Git Commands

```bash
git status
git diff
git diff --check
git add -A
git commit -m "feat: description"
git log --oneline
```

注意：

- `uv.lock` 应提交。
- `.venv/` 不提交。
- `.env` 和私钥不得提交。
- 不将真实 API Key 或 RPC 密钥写入源码。

---

## 11. Engineering Principles

本项目遵循以下设计原则。

### 1. Separation of Concerns

不同模块只负责自己的职责。

```text
LLM
Business Logic
Agent Runtime
Blockchain Tools
RPC
Execution
Security
```

不要让一个模块同时负责所有逻辑。

### 2. Deterministic First

先实现确定性流程，再逐步引入 LLM。

不依赖 LLM 的逻辑应该尽可能由普通程序处理。

### 3. Exact Financial Arithmetic

链上资产数量使用最小单位整数表示。

例如：

```text
1 ETH = 10^18 Wei
```

避免使用 `float` 进行资产精度计算。

### 4. Testability

外部依赖应该可以被 Mock，核心逻辑应该可以独立测试。

### 5. Failure by Design

主动模拟：

- RPC Timeout
- Network Failure
- Invalid Data
- Node Exception
- Retry Exhaustion
- Unexpected Errors

通过故障实验验证系统行为，而不只是测试成功路径。

### 6. Security First

未来涉及交易签名和执行时：

- LLM 不直接掌握私钥。
- 交易必须经过参数验证。
- 高风险操作需要明确授权。
- 交易执行前进行模拟和风控。
- 外部数据默认视为不可信输入。

---

## 12. Future Development

项目将根据实际学习和实现情况逐步扩展。

计划研究方向包括：

| Area | Planned Capabilities |
|---|---|
| LangGraph | Checkpoint、Persistence、Interrupt |
| LLM | Intent Parsing、Structured Output、Planner |
| Tool Calling | Dynamic Tool Selection |
| Blockchain | ERC20、ABI、Storage、Contract Calls |
| RAG | Protocol Docs、Governance、On-chain Evidence |
| Memory | Thread State、Long-term Memory |
| Transaction | Transaction Builder、Gas、Nonce |
| Simulation | Anvil Fork、Transaction Simulation |
| Risk Engine | Policy、Slippage、Allowance、Oracle |
| Human Approval | Human-in-the-loop |
| AI Security | Prompt Injection、Tool Security |
| MCP | Blockchain MCP Server |
| Multi-Agent | Research Agent、Risk Agent、Execution Agent |

所有功能以实际完成的代码、测试和文档为准，不将规划中的功能视为已实现能力。

---

## 13. Learning Documentation

项目知识记录和实验记录统一放在 `docs/`。

```text
docs/
├── architecture/
│   └── overview.md
│
├── learning/
│   ├── 00-project-bootstrap.md
│   └── 01-deterministic-web3-agent.md
│
└── experiments/
    ├── README.md
    └── rpc-failure-retry.md
```

学习文档记录原理、设计决策和代码实现。

实验文档记录测试环境、预期现象、实际结果、故障原因和修复方案。

---

## 14. Project Philosophy

ChainOps Agent 不以完成一个简单的 AI Demo 为目标。

真正的目标是理解并掌握：

```text
Python Engineering
       |
       v
Distributed Systems
       |
       v
LangGraph / Agent Runtime
       |
       v
LLM / RAG / MCP
       |
       v
Blockchain / EVM
       |
       v
DeFi / Protocol
       |
       v
Security / Risk / Execution
```

每一个阶段都要求：

**Understand → Implement → Test → Break → Fix → Document**

最终构建一个具备工程质量、可测试、可扩展和安全边界清晰的 Web3 Agent 系统。

---

**Project:** ChainOps Agent
**Language:** Python
**Python Version:** 3.12+
**Package Manager:** uv
**Agent Framework:** LangGraph
**Blockchain Interface:** web3.py
**Local EVM:** Foundry Anvil
