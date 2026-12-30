# 01 — Deterministic Web3 Agent

> Milestone: M1 — Deterministic Web3 Agent
> Project: ChainOps Agent
> Python: 3.12+
> Dependency manager: uv
> Agent orchestration: LangGraph
> Blockchain client: web3.py
> Local EVM: Foundry Anvil

## 1. Learning objectives

本阶段从零实现一个不依赖 LLM 的确定性 Web3 工作流，重点理解 LangGraph 的执行模型，以及 Python 应用如何通过 web3.py 和 JSON-RPC 查询 EVM 链上状态。

本阶段覆盖：

- LangGraph：State、Node、Edge、Conditional Edge、RetryPolicy
- Python：模块命名空间、函数引用、Monkeypatch、异常链、dataclass、logging
- Web3：web3.py、HTTP JSON-RPC、Anvil、ETH / Wei
- 工程实践：分层设计、单元测试、集成测试、故障注入和错误处理

当前实现是一个**确定性工作流（deterministic workflow）**，尚未集成 LLM，也不具备由模型自主规划或选择工具的能力。

## 2. Project behavior

程序接收一个 Ethereum 地址和 ETH 余额阈值，读取该地址的链上 ETH 余额，然后判断余额是否达到阈值。

示例：

```bash
uv run chainops-agent \
  --address 0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266 \
  --threshold-eth 5000
```

预期业务结果（Anvil 默认账户）：

```text
=== ChainOps Agent ===
Address:       0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266
Balance:       10000 ETH
Balance Wei:   10000000000000000000000
Threshold:     5000 ETH
Eligible:      True
Message:       Balance check passed. The wallet meets the required balance threshold.
```

这里的 `Eligible` 只表示余额达到用户给定的阈值，不代表钱包具备实际交易资格，也不构成资金或交易风险判断。

## 3. Architecture

### 3.1 Runtime call path

```text
User / CLI
    |
    v
main.py
    |
    v
Application Layer
    |
    v
graph.invoke(initial_state)
    |
    v
LangGraph
    |
    +--> get_balance_node
    |        |
    |        v
    |    get_eth_balance
    |        |
    |        v
    |      web3.py
    |        |
    |        v
    |    HTTP JSON-RPC
    |        |
    |        v
    |      Anvil / EVM
    |
    v
check_balance_node
    |
    v
Conditional Routing
    |
    +--> eligible_node ------> END
    |
    +--> insufficient_node -> END
```

### 3.2 Responsibilities

| Module | Responsibility |
|---|---|
| `main.py` | CLI 参数解析、调用应用层、展示结果、设置退出码和日志级别 |
| `application.py` | 调用 Graph，将已知业务异常转换为结构化结果 |
| `state.py` | 定义 Graph 共享状态的数据结构 |
| `nodes.py` | 实现读取余额、比较阈值和分支处理逻辑 |
| `routing.py` | 根据 State 决定下一步执行哪个 Node |
| `graph.py` | 注册 Nodes、配置 Edges 和 RetryPolicy、编译 Graph |
| `errors.py` | 定义应用层异常类型 |
| `tools/evm.py` | 封装 EVM RPC 查询和底层网络异常转换 |
| `tests/unit/` | 不依赖真实 Anvil 的单元测试 |
| `tests/integration/` | 依赖正在运行的 Anvil 的集成测试 |
| `scripts/` | 本地链检查和 Graph 可视化等开发辅助脚本 |

## 4. LangGraph fundamentals

### 4.1 State

State 是 Graph 执行期间在 Nodes 之间共享的数据。当前项目使用 `TypedDict` 描述 State：

```python
from typing import TypedDict


class AgentState(TypedDict, total=False):
    # User input
    address: str
    threshold_wei: int

    # Blockchain data
    balance_wei: int

    # Business decision and output
    eligible: bool
    message: str
```

字段含义：

| Field | Type | Description |
|---|---|---|
| `address` | `str` | 待查询的钱包地址 |
| `threshold_wei` | `int` | 用户输入的余额阈值，单位 Wei |
| `balance_wei` | `int` | 从链上读取的 ETH 余额，单位 Wei |
| `eligible` | `bool` | 余额是否达到阈值 |
| `message` | `str` | 最终业务结果说明 |

`total=False` 表示 TypedDict 中的字段不是构造字典时全部必需的键。它是静态类型描述，不会自动在运行时验证每个值的类型。

### 4.2 Node

Node 是 Graph 中执行一项工作的函数。当前项目的 Nodes 是：

- `get_balance_node`：调用链上工具读取余额。
- `check_balance_node`：比较余额和阈值。
- `eligible_node`：生成余额达标的结果消息。
- `insufficient_node`：生成余额未达标的结果消息。

Node 接收当前 State，并返回需要更新的字段。例如：

```python
def check_balance_node(state: AgentState) -> AgentState:
    balance_wei = state["balance_wei"]
    threshold_wei = state["threshold_wei"]

    eligible = balance_wei >= threshold_wei

    return {"eligible": eligible}
```

### 4.3 State Update

Node 返回的字典表示 State Update（状态更新），不是要求 Node 每次重新构造完整 State。

例如，初始 State：

```python
{"address": "0xf39...", "threshold_wei": 5000 * 10**18}
```

`get_balance_node` 返回：

```python
{"balance_wei": 10000 * 10**18}
```

后续 Node 接收到的 State 会包含已有字段和本次更新后的字段：

```python
{
    "address": "0xf39...",
    "threshold_wei": 5000 * 10**18,
    "balance_wei": 10000 * 10**18,
}
```

准确地说，LangGraph 根据 State channel 的 reducer 规则应用 Node 返回的更新。当前这些普通字段使用默认更新行为，后续如有列表追加或多个并发 Node 更新同一字段的需求，需要进一步设计 reducer。

### 4.4 Edge and Conditional Edge

普通 Edge 定义固定的执行顺序，例如：

```python
builder.add_edge("get_balance", "check_balance")
```

Conditional Edge 根据当前 State 选择后续 Node。当前路由逻辑返回 `eligible` 或 `insufficient`：

```python
from typing import Literal


def route_after_balance_check(
    state: AgentState,
) -> Literal["eligible", "insufficient"]:
    if state["eligible"]:
        return "eligible"
    return "insufficient"
```

Graph 将路由结果映射到实际节点：

```python
builder.add_conditional_edges(
    "check_balance",
    route_after_balance_check,
    {
        "eligible": "eligible_node",
        "insufficient": "insufficient_node",
    },
)
```

路由函数负责决定下一步去哪里；业务 Node 负责执行对应工作。一次执行只会按照路由结果走选中的分支，图上显示两条边表示两种可能路径，不表示两条路径会同时执行。

## 5. Python testing concepts: imports and monkeypatch

单元测试通过 `monkeypatch` 替换 RPC 函数，使 Graph 测试不需要连接 Anvil。

`nodes.py` 中使用：

```python
from .tools.evm import get_eth_balance
```

这会在 `nodes` 模块的全局命名空间中建立一个名称 `get_eth_balance`，它引用导入时取得的函数对象。

测试中：

```python
def fake_get_eth_balance(address: str) -> int:
    calls.append(address)
    return BALANCE_WEI


monkeypatch.setattr(
    nodes,
    "get_eth_balance",
    fake_get_eth_balance,
)
```

其效果相当于在测试期间执行：

```python
nodes.get_eth_balance = fake_get_eth_balance
```

`get_balance_node` 在运行时会从 `nodes` 模块的全局命名空间查找 `get_eth_balance`，因此会调用替换后的 Fake 函数。

重要原则：**Patch where the object is looked up（在被测代码实际查找对象的位置替换）**。这里应替换 `nodes.get_eth_balance`，而不是只替换 `tools.evm.get_eth_balance`，因为 `nodes.py` 已经通过 `from ... import ...` 绑定了自己的名称。

pytest 的 `monkeypatch` fixture 会在测试结束后恢复被替换的属性。`calls` 列表则用于断言 Fake 函数被调用的次数和参数。

## 6. Blockchain integration: web3.py, JSON-RPC and Anvil

### 6.1 Call path

```text
Python application
      |
      v
web3.py
      |
      v
HTTPProvider
      |
      v
HTTP JSON-RPC request
      |
      v
Anvil node
      |
      v
EVM state query
```

`web3.py` 是 Python 客户端库，不是区块链本身，也不代替节点执行共识。当前余额查询使用：

```python
w3.eth.get_balance(checksum_address)
```

它通过 JSON-RPC 的 `eth_getBalance` 方法请求节点读取账户余额。

### 6.2 Local Anvil configuration

本地开发环境使用：

```text
RPC URL:  http://127.0.0.1:8545
Chain ID: 31337
```

Anvil 默认启动时提供测试账户和测试 ETH。其默认私钥是公开的，只能用于本地开发，不能用于真实网络或真实资金。

常用检查命令：

```fish
anvil

cast block-number --rpc-url http://127.0.0.1:8545
cast chain-id --rpc-url http://127.0.0.1:8545

cast balance \
  0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266 \
  --rpc-url http://127.0.0.1:8545
```

### 6.3 ETH and Wei precision

```text
1 ETH = 10^18 Wei
```

RPC 返回的余额以 Wei 表示。项目内部使用整数保存链上金额，CLI 使用 `Decimal` 解析用户输入，再转换为 Wei。不要使用 `float` 进行资产数量的精确比较。

当前数据流：

```text
CLI decimal string
       |
       v
    Decimal
       |
       v
    Wei int
       |
       v
   Agent State
       |
       v
  integer comparison
```

## 7. Application layer and structured errors

Application Layer 将 Graph 执行与 CLI 参数处理、输出展示分离。

当前结果对象使用 `dataclass` 表达：

```python
@dataclass(frozen=True)
class AgentExecutionResult:
    ok: bool
    state: AgentState | None = None
    error_code: str | None = None
    message: str | None = None
```

机器可根据 `error_code` 判断错误类型；用户通过 `message` 阅读说明。`frozen=True` 防止结果对象的字段被重新赋值，但不会递归冻结 `state` 内部的字典。

当前自定义异常：

| Exception | Meaning | Handling |
|---|---|---|
| `InvalidAddressError` | 地址格式无效 | 不重试，转换成 `INVALID_ADDRESS` |
| `RpcUnavailableError` | RPC 连接或请求暂时不可用 | 由 LangGraph RetryPolicy 重试；耗尽后转换成 `RPC_UNAVAILABLE` |
| 其他未预期异常 | 未分类的程序或运行时错误 | 不被应用层吞掉，继续传播 |

底层 HTTP 网络异常在 `tools/evm.py` 中转换为 `RpcUnavailableError`。使用 `raise ... from exc` 保留原始异常链，以便调试。

## 8. RetryPolicy and failure behavior

`get_balance` Node 配置 LangGraph `RetryPolicy`：

| Parameter | Current value | Meaning |
|---|---:|---|
| `max_attempts` | 3 | 最大总尝试次数，包含第一次执行 |
| `initial_interval` | 0.2 s | 初始重试等待时间 |
| `backoff_factor` | 2.0 | 退避时间增长倍数 |
| `max_interval` | 1.0 s | 最大等待间隔 |
| `jitter` | `False` | 当前关闭随机扰动，便于实验复现 |
| `retry_on` | `RpcUnavailableError` | 只对指定异常进行重试 |

当前 web3.py `HTTPProvider` 内部异常自动重试被关闭，避免与 LangGraph 重试叠加；本项目在 Graph 层统一管理 Node 重试。

注意：重试只适用于被明确分类为暂时性故障的操作。无效地址属于输入错误，不应该重试。涉及交易广播时，还必须单独处理交易是否已经被节点接收、nonce 和幂等性，不能把只读查询的重试策略直接套用到有副作用的交易操作。

## 9. Logging

使用 Python 标准库 `logging`，而不是长期依赖 `print()` 调试。

- 普通模式：显示结果和必要的 Warning / Error。
- `--verbose`：将 `chainops_agent` 自身日志级别调整为 DEBUG。
- 第三方库（例如 web3.py、urllib3）默认不跟随应用日志一起输出 DEBUG。

运行调试模式：

```fish
uv run chainops-agent \
  --address 0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266 \
  --threshold-eth 5000 \
  --verbose
```

## 10. Testing strategy

项目使用 Unit Tests 和 Integration Tests 两层测试。

### 10.1 Unit tests

目录：`tests/unit/`

默认运行：

```fish
uv run pytest -v
```

单元测试通过 Mock / Monkeypatch 隔离真实 RPC，覆盖：

- 余额高于阈值
- 余额等于阈值
- 余额低于阈值
- 暂时性 RPC 异常发生后重试成功
- 不符合重试条件的异常不重试
- 重试耗尽后异常传播
- Application Layer 对已知错误的结构化转换
- 未预期异常继续传播

### 10.2 Integration tests

目录：`tests/integration/`

先启动 Anvil，再运行：

```fish
uv run pytest tests/integration -v
```

集成测试覆盖：

- web3.py 能否连接本地 Anvil
- Chain ID 是否符合预期
- 真实 ETH 余额查询是否正确
- LangGraph 是否能通过真实 RPC 完成工作流

默认 `pytest` 的 `testpaths` 配置为 `tests/unit`，所以日常单元测试不会隐式依赖正在运行的 Anvil。

## 11. Failure experiments

### 11.1 Anvil shutdown

操作：启动 Anvil 并验证连接，然后使用 `Ctrl+C` 停止 Anvil，再运行集成测试。

已观察到的行为：

- `w3.is_connected()` 返回 `False`。
- 余额工具无法完成 RPC 查询，并抛出 `RpcUnavailableError`。
- Graph 在 `get_balance` Node 处失败。
- 后续 `check_balance` 和条件分支不会执行。

### 11.2 Transient RPC failure and recovery

单元测试用 Fake RPC 函数模拟：

```text
Attempt 1 -> RpcUnavailableError
Attempt 2 -> RpcUnavailableError
Attempt 3 -> return balance successfully
```

第三次尝试成功后，Graph 继续执行后续 Node。

### 11.3 Retry exhaustion

单元测试让 Fake RPC 每次都抛出 `RpcUnavailableError`：

```text
Attempt 1 -> failure
Attempt 2 -> failure
Attempt 3 -> failure
                  |
                  v
       RetryPolicy exhausted
                  |
                  v
        Application Layer
                  |
                  v
          RPC_UNAVAILABLE
```

CLI 对业务失败返回非零退出码。实际实验中 fish 的 `$status` 为 `1`。

### 11.4 Invalid address

传入 `invalid-address` 后，地址校验在 RPC 请求之前失败。它不会进入 RPC 重试，Application Layer 返回 `INVALID_ADDRESS`。

## 12. Engineering principles learned

1. State、Node、Routing 和 Tool 应有清晰职责边界。
2. Node 返回 State Update；不要把它误解为每次都替换整个 State。
3. 普通 Edge 定义固定流程，Conditional Edge 根据状态选择路径。
4. 单元测试用 Mock 隔离外部依赖；集成测试验证真实组件协作。
5. Python Monkeypatch 应替换被测模块实际查找依赖的名称。
6. 链上资产使用最小单位整数保存和比较。
7. 只对明确识别的暂时性异常重试。
8. RPC 故障不能伪装成零余额或正常业务结果。
9. 应用层只捕获明确知道如何处理的业务异常，不应吞掉未知程序错误。
10. 日志需要区分应用自身日志与第三方库日志。

## 13. M1 validation record

本阶段最近一次提供的测试结果：

| Check | Result |
|---|---:|
| Unit tests | 10 passed |
| Integration tests | 3 passed |
| Ruff | Passed |
| `git diff --check` | 后续 README 空格修正后需重新确认 |
| CLI normal mode | Passed |
| CLI verbose mode | Passed |
| Invalid address handling | Passed |
| RPC retry exhaustion | Passed |
| CLI failure exit code | 1 |

以上记录对应当时的 M1 开发版本。代码再次修改后，应重新运行测试，不应仅依赖这份历史记录。

## 14. Next topics

后续阶段再逐步引入：

- LangGraph Checkpoint / Persistence
- Interrupt / Human-in-the-loop
- LLM integration and structured output
- Planner Node
- Tool Calling
- RAG and protocol research
- Transaction planning and simulation
- Risk / policy engine
- MCP and multi-agent architecture

这些能力尚未包含在当前 M1 实现中。
