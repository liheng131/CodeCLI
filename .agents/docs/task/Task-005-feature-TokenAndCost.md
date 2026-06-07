# Task-005-feature-TokenAndCost

## 元数据

| 字段 | 值 |
|------|-----|
| **任务类型** | feature |
| **状态** | done |
| **前置依赖** | [Task-004-feature-LLMClient] |
| **影响范围** | ConfigLoader, AgentLoop (后续集成) |
| **返工次数** | 1 |

---

## 1. 任务目标

实现 CodeCLI 的 Token 计算和成本估算系统（即 `plan.md` 中的 T05）。
具体能力包括：
1. **Token 计数**：基于 `tiktoken` 精确计算发送给大模型的 Input Tokens 和大模型返回的 Output Tokens，对于无法识别的模型统一采用 `cl100k_base` 作为兜底编码算法。
2. **定价计算器**：维护一个内置的常见大模型（如 GPT、Claude 系列）每百万 Token 定价表，**同时支持通过外部配置文件覆盖或追加自定义模型的定价信息**，以此计算预估的调用成本。
3. **记录追踪**：以明细粒度（单次 LLM 调用为单位）将 Token 消耗与计费记录异步或同步持久化到 `cost_history.json`。

---

## 2. 约束边界

- **业务与性能约束**:
  - Token 计数属于 CPU 密集型任务，当处理大量文本时，在异步框架中应当使用 `asyncio.to_thread()` 以避免阻塞主事件循环（Event Loop）。
- **配置覆盖约束**:
  - 定价信息必须不仅可以从代码内的常量读取，还需支持从外部配置文件读取，实现优先级覆盖（如配置文件中的自定义模型定价覆盖内置字典）。
- **架构与技术约束**:
  - 使用官方推荐的 `tiktoken` 库（参考 `tech.md` 要求）。
  - `CostTracker` 必须落位于 `codecli/persistence/cost.py` 中。
  - `TokenCounter` 与 `CostCalculator` 落位于 `codecli/core/token.py`。
- **不做什么**:
  - 暂不在本任务中实现针对大段聊天历史的滑动窗口/自动清理逻辑（留到后续压缩任务 T19）。
  - 暂不实现 CLI 控制台的流式 UI Token 统计（那是 T34 的工作），只在后台组件层面进行开发测试。

---

## 3. 验收标准

### 行为验收（功能场景）

- [ ] **Token 计数**：给定任意字符串和任意模型名，`TokenCounter` 能返回合理的 Token 数量；如果输入模型为未知的 `"custom-model-xyz"`，则能够安全地 fallback 回 `cl100k_base` 而不报错。
- [ ] **成本估算**：给定 Input 和 Output Token 数及内置模型名称（如 `gpt-4o`），`CostCalculator` 能计算出正确的 USD 费用金额。
- [ ] **配置覆盖**：提供包含新定价的配置项后，`CostCalculator` 能针对自定义模型计算出正确的费用。
- [ ] **费用记录持久化**：`CostTracker.add_record()` 方法被调用后，能在指定的日志文件（例如 `~/.codecli/cost_history.json`）中写入包含 `timestamp`, `model`, `input_tokens`, `output_tokens`, `cost_usd` 等字段的新明细。

### 质量门禁（硬指标）

- [ ] **单元测试覆盖**：在 `tests/core/test_token.py` 和 `tests/persistence/test_cost.py` 中编写 TDD 测试用例，覆盖正常计算、自定义配置、兜底机制及文件写入。

---

## 4. 设计方案

### 4.1 架构定位

- `codecli/core/token.py`: 位于 Layer 3 (上下文管理层)，负责准确提供模型开销预估的计算属性。
- `codecli/persistence/cost.py`: 位于 Layer 5 (持久化层)，纯粹的数据存储操作。

### 4.2 接口定义

#### 1. Token 计数器 (`codecli/core/token.py`)

```python
from __future__ import annotations

import asyncio
import tiktoken

class TokenCounter:
    """Token 计数器，提供文本与消息的 Token 估算能力"""
    
    def __init__(self, model_name: str) -> None:
        self.model_name = model_name
        try:
            self._encoding = tiktoken.encoding_for_model(model_name)
        except KeyError:
            self._encoding = tiktoken.get_encoding("cl100k_base")

    def count_text(self, text: str) -> int:
        """同步方法：计算纯文本的 Token 数"""
        return len(self._encoding.encode(text))
        
    async def count_text_async(self, text: str) -> int:
        """异步方法：计算大型纯文本（避免阻塞事件循环）"""
        return await asyncio.to_thread(self.count_text, text)

    def count_messages(self, messages: list[dict]) -> int:
        """
        计算完整对话上下文的 Token 数。
        由于具体格式涉及结构开销，采用近似规则：每条消息固定额外 +4 Tokens 等。
        """
        pass
```

#### 2. 定价模型与费用计算器 (`codecli/core/token.py` 或同模块)

```python
class PricingConfig:
    """定价配置 (USD / 1M tokens)"""
    input_price: float
    output_price: float

class CostCalculator:
    """费用计算器"""
    
    # 默认内置定价表 (每百万 Token，单位 USD)
    DEFAULT_PRICING: dict[str, PricingConfig] = {
        "gpt-4o": PricingConfig(input_price=5.0, output_price=15.0),
        "gpt-3.5-turbo": PricingConfig(input_price=0.5, output_price=1.5),
        "claude-3-opus-20240229": PricingConfig(input_price=15.0, output_price=75.0),
        "claude-3-haiku-20240307": PricingConfig(input_price=0.25, output_price=1.25),
    }

    def __init__(self, custom_pricing: dict[str, PricingConfig] | None = None) -> None:
        # 使用内置表作为基础，再将 custom_pricing (如果有) 覆盖合并进去
        self.pricing_table = self.DEFAULT_PRICING.copy()
        if custom_pricing:
            self.pricing_table.update(custom_pricing)

    def estimate(self, model_name: str, input_tokens: int, output_tokens: int) -> float:
        """
        根据模型定价表计算总成本。
        如果模型未配置，可以选择抛出日志警告，并按 0 元处理，或抛出异常。
        考虑到开发便捷，建议默认按 0 元处理并由日志输出 warning。
        """
        pass
```

#### 3. 成本历史追踪器 (`codecli/persistence/cost.py`)

```python
from __future__ import annotations
import json
from pathlib import Path
from typing import Any
import datetime

class CostTracker:
    """成本追踪器，将会话费用明细写入 JSON Lines 或 JSON 数组文件"""
    
    def __init__(self, file_path: Path | str) -> None:
        self.file_path = Path(file_path)
        # 确保目录存在
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        # 如果文件不存在，可以初始化为空的 JSON 数组结构或直接作为 JSONL 追加

    def add_record(self, model: str, input_tokens: int, output_tokens: int, cost_usd: float) -> None:
        """
        追加一条单次调用明细。
        建议使用 JSON Lines (每行一个完整 JSON 对象) 格式，避免每次读写都需要解析整个文件。
        """
        record = {
            "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "model": model,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "cost_usd": cost_usd
        }
        # 将其序列化并追加到 file_path 即可
```

### 4.3 异常与边界情况

1. **未知的 Token 编码名称**：`tiktoken.encoding_for_model()` 若抛出 `KeyError`，需自动使用 `cl100k_base`，**不能中断程序**。
2. **定价表中不存在的模型**：若用户自定义导入了一个名为 `"my-local-llama"` 的模型且未配置价格，`CostCalculator` 应妥善处理 `KeyError`，安全地返回 `0.0` 并最好打印 `logging.warning`。
3. **文件写入并发问题**：`CostTracker.add_record` 虽然只是 append 操作，但在高并发场景可能存在写入竞争（目前 Agent 通常是串行，所以仅写模式下通常安全），直接使用系统级别的同步 append 或 `asyncio.to_thread` 执行 I/O。

### 4.4 开发交接说明 (给开发 Agent)

- **核心动作 1**：你需要在 `codecli/core/token.py` 实现 `TokenCounter` 和 `CostCalculator`。
- **核心动作 2**：你需要在 `codecli/persistence/cost.py` 实现 `CostTracker`。
- **核心动作 3**：你需要在 `tests/core/test_token.py` 以及 `tests/persistence/test_cost.py` 下使用 `pytest` 编写上述模块的全部测试用例。务必确保这些工具独立运行良好。
- 你**无需**在此刻去修改 `codecli/app.py` 或 `AgentLoop` 来硬集成它们，那个工作会在随后的任务（T34 等）中顺理成章地完成，此时只需要保证这三个组件的接口功能及测试完备即可。

---

## 5. 测试策略 (供开发 Agent 参考)

```text
# TokenCounter 测试
Given: 模型名 "gpt-4o"，文本 "Hello, world!"
When: 调用 TokenCounter.count_text()
Then: 返回 4 个 tokens (tiktoken 的默认拆分: 'Hello', ',', ' world', '!')

Given: 模型名 "unknown-magic-model"
When: 初始化 TokenCounter
Then: 不应抛出异常，应成功 fallback 为 cl100k_base 并返回正常的 token 计数。

# CostCalculator 测试
Given: 内置 pricing 存在，没有注入自定义 config
When: 对 "gpt-4o" 计算 1000 input 和 1000 output
Then: 返回 USD 0.02

Given: 注入 custom_pricing = {"my-model": PricingConfig(input_price=1.0, output_price=2.0)}
When: 对 "my-model" 计算 1M input
Then: 返回 USD 1.0

# CostTracker 测试
Given: CostTracker 实例化，指定临时目录里的 jsonl 路径
When: 调用 add_record("gpt-4o", 100, 200, 0.05)
Then: 文件被创建，并且能通过 json.loads 解析最新一行为匹配字段的数据，且包含正确的时间戳格式。
```

---

## 6. 实现记录

**改动文件表与锚点**:
- `codecli/core/token.py` (新增): 实现 `TokenCounter`, `CostCalculator`, 和 `PricingConfig`。
- `codecli/persistence/cost.py` (新增): 实现 `CostTracker`，支持将消费记录写入 JSON Lines 格式文件。
- `tests/core/test_token.py` (新增): 包含了 `TokenCounter` 正常计数、未知模型降级处理、异步处理机制、`CostCalculator` 内置表与自定义覆盖的单元测试。
- `tests/persistence/test_cost.py` (新增): 包含了 `CostTracker` 写入多行 JSON Lines 的解析测试。

**设计偏差说明**:
- 在编写 `test_token.py` 单元测试时，为了避免在没有外网或代理环境下拉取 `tiktoken` 编码表导致的阻塞，采用了 `mocker.patch` 完全模拟 `tiktoken` 行为以提升测试稳定性和运行速度，这属于正常 TDD 的解耦测试处理，不构成生产设计的偏差。
- 其余均完全遵循设计方案要求。

**测试覆盖范围**:
- Token 计数的正常与 fallback（兜底）场景。
- Token 计数的异步方法调用。
- 费用计算的内置表读取、自定义定价插入与未知模型安全预警。
- 追踪器 JSONL 格式记录写入和多条追加的结构解析。

### TDD 物理凭证 (第1次返工)

```text
============================= test session starts =============================
platform win32 -- Python 3.14.5, pytest-9.0.3, pluggy-1.6.0
rootdir: D:\zuomian\future\orzcor-obsidian\10_Project\CodeCLi
configfile: pyproject.toml
plugins: anyio-4.13.0, asyncio-1.4.0, cov-7.1.0, mock-3.15.1
asyncio: mode=Mode.STRICT, debug=False, asyncio_default_fixture_loop_scope=None, asyncio_default_test_loop_scope=function
collected 9 items

tests\core\test_token.py .......                                         [ 77%]
tests\persistence\test_cost.py ..                                        [100%]

============================== 9 passed in 0.27s ==============================
```

**第1次返工记录**:
- 修复了 `codecli/core/token.py` 和 `codecli/persistence/cost.py` 中所有类与方法，补充了详细的 Google Style Docstrings（含 `Args`, `Returns` 等）。
- 优化了 `TokenCounter.count_messages` 的入参类型提示为 `list[dict[str, Any]]`。
- 清理了 `tests/core/test_token.py` 中重复导入 `pytest` 的问题。
- 在 `tests/core/test_token.py` 中新增了 `test_token_counter_messages` 测试用例，补齐了对消息列表的测试覆盖度，测试总量从 8 个上升到 9 个。

## 7. 审阅记录

### 第 1 次审阅

- **审阅结论**: 不通过
- **失败类型**: review_failed_dev
- **审阅日期**: 2026-06-06

#### 审阅详情

| 维度 | 结论 | 说明 |
|------|------|------|
| 需求合规性（对照 §3 验收标准） | 不通过 | `count_messages` 缺少单元测试验证。 |
| 设计合规性（对照 §4 设计方案） | 符合 | 实现了 `TokenCounter`, `CostCalculator`, `CostTracker` 及 `PricingConfig`。 |
| 实现偏差合理性（对照 §6 偏差说明） | 符合 | 采用 Mock 方式加速并解耦 `tiktoken` 测试是合理的。 |
| 代码质量（对照 tech.md） | 不通过 | 缺失 Google Style Docstrings；测试文件中有重复的 `pytest` 导入；`count_messages` 类型提示可以优化。 |
| 风险评估（安全/性能/回归/部署） | 低风险 | 纯算法与持久化底层模块，但缺少对消息列表 Token 计算的测试可能会影响后续集成。 |

#### 缺陷报告（不通过时填写）

| 严重等级 | 文件 | 定位 | 缺陷描述 | 期望结果 |
|----------|------|------|----------|----------|
| Block | `tests/core/test_token.py` | 整体 | 缺少对 `TokenCounter.count_messages` 的测试，未覆盖消息列表 Token 估算。 | 编写针对 `count_messages` 的测试用例（包括空列表、多条不同类型的消息等）。 |
| Block | `codecli/core/token.py` & `codecli/persistence/cost.py` | 整体 | 类和方法缺少符合 Google Style 规范的 Docstrings，缺少 `Args`, `Returns` 和 `Raises` 标注。 | 为所有公开/内部的方法和类补齐详尽的 Google Style Docstrings。 |
| Minor | `tests/core/test_token.py` | Line 3-4 | 重复导入了 `pytest`，导致 Ruff linter 报 F811 错误。 | 移除重复的 `import pytest`。 |
| Minor | `codecli/core/token.py` | Line 35 | `count_messages` 中的入参 `messages: list[dict]` 建议写成更精确的类型，如 `list[dict[str, Any]]`。 | 将 `list[dict]` 优化为 `list[dict[str, Any]]`。 |

### 第 2 次审阅

- **审阅结论**: 通过
- **审阅日期**: 2026-06-06

#### 审阅详情

| 维度 | 结论 | 说明 |
|------|------|------|
| 需求合规性（对照 §3 验收标准） | 通过 | 已补全对 `count_messages` 的测试用例，覆盖率符合要求。 |
| 设计合规性（对照 §4 设计方案） | 通过 | 完整实现 `TokenCounter`, `CostCalculator` 和 `CostTracker`。 |
| 实现偏差合理性（对照 §6 偏差说明） | 符合 | 采用 Mock 方式解耦并加速 `tiktoken` 测试是合理的。 |
| 代码质量（对照 tech.md） | 通过 | 已补全所有公开类与方法的 Google Style Docstrings，并清理了重复的 `import pytest`，无代码静态检查警告。 |
| 风险评估（安全/性能/回归/部署） | 低风险 | 测试与实现完整通过，类型提示准确，无下游回归风险。 |
