# Task-004-feature-LLMClient

## 元数据

| 字段 | 值 |
|------|-----|
| **任务类型** | feature |
| **状态** | done |
| **前置依赖** | [Task-003-feature-异常体系与日志系统] |
| **影响范围** | 无 |
| **返工次数** | 1 |
| **创建时间** | 2026-06-06 |
| **最后更新** | 2026-06-06 |

---

## 1. 任务目标

> 从 plan.md 提取的任务意图，明确"做什么"和"为什么做"。必须具体、可衡量。

实现 `LLMClient` 类，封装 `AsyncOpenAI`。主要提供流式 (`chat`) 和非流式 (`chat_no_stream`) 的接口，能够发起 Chat Completion 请求。流式请求需能够从 stream chunks 中产生增量文本内容和 `tool_calls` 参数增量，最终在上层可以组装出完整的 `AssistantMessage`。同时需处理 OpenAI 兼容 API 可能返回的常见错误（如限流、超时等），实现指数退避重试，保证模型通信的鲁棒性。

---

## 2. 约束边界

> 硬性约束。设计 Agent 在设计前填写，开发 Agent 必须严格遵守。

- **业务与性能约束**: 需提供流式生成过程中的增量块供其他组件渲染，重试策略默认最大重试 3 次。
- **安全与权限约束**: API Key 的读取已在配置系统（AppConfig）完成，本模块从传入的配置读取，不自行读取环境变量。
- **架构与技术约束**: 仅使用官方 `openai>=1.30.0` 库。所有请求必须是异步的 (`AsyncOpenAI`)。
- **兼容性约束**: 必须兼容标准的 OpenAI Chat Completion API 数据结构（消息格式等）。
- **可观测性约束**: 遇到重试和错误时需使用自定义日志系统输出相关 warning 和 error 日志。
- **错误处理约束**: 对于 `openai.APIError` 及其子类，如 429 或 5xx 错误进行重试。重试耗尽后抛出对应的 `CodeCLIError` 的子类（如 `LLMCommunicationError` 等）。
- **不做什么**: 不包含任何非 OpenAI 标准协议的支持；不实现本地 Token 计算器（属于 T05 任务）；不引入 `litellm` 等第三方多模型兼容库。

---

## 3. 验收标准

> 分两类：**行为验收**（功能是否正确）和**质量门禁**（测试/性能硬指标）。

### 行为验收（功能场景）

- [ ] **正常路径**: 单独调用 `LLMClient.chat()` 发送消息，能够产出增量流（含文本），在上层能够拼接成具有正确 `content` 字段的 `AssistantMessage`。
- [ ] **工具调用流式解析**: 若模型返回工具调用，能够提供增量的函数参数片段，在上层可正确组装具有 `tool_calls` 结构数组的 `AssistantMessage`。
- [ ] **异常恢复**: 遇到 429/5xx 等网络或服务端错误时，进行指数退避并重试，成功返回结果。重试耗尽则抛出业务异常。

### 质量门禁（硬指标）

- [ ] **测试覆盖场景**: 必须使用 mock 测试覆盖正常对话流、工具调用流，以及模拟抛出异常并触发重试、重试耗尽等情况。
- [ ] **性能基线**: 框架层封装引入的延迟不得超过 50ms。
- [ ] **回归保护**: 此为新模块，暂无回归风险。

---

## 4. 设计方案

### 4.1 架构定位

`LLMClient` 位于系统最底层的“LLM 接口层”，专门负责与底层模型（OpenAI 兼容接口）通信，供上层 `AgentLoop`、`ContextManager` 或后续需要进行 LLM 生成的模块直接调用。

### 4.2 组件分解

在 `codecli/llm/client.py` 中实现：
- `StreamChunk` (dataclass / Pydantic BaseModel): 用于封装流式产出的每一块增量数据（包含 `delta_content`, `delta_tool_calls`, `usage` 统计）。
- `AssistantMessage` (Dict / TypedDict): 遵循 OpenAI 标准字典格式的完整回复结构。
- `LLMClient`: 封装 `AsyncOpenAI` 的核心类，包含流式(`chat`)和非流式(`chat_no_stream`)接口，并集成错误退避重试装饰器。

### 4.3 数据流

- **入参**: `messages` (列表), `tools` (可选的工具列表), `ModelConfig` 初始化参数。
- **处理**: 调用 `AsyncOpenAI.chat.completions.create` (流式使用 `stream=True`，带有 `stream_options={"include_usage": True}` 以获取 usage 统计信息)。
- **流式出参**: 通过异步迭代 `yield StreamChunk`，不断抛出增量供消费者（如 `StreamingDisplay` 或 `StreamCollector`）处理和最终组装。

### 4.4 接口定义

```python
from typing import AsyncIterator, Any
from pydantic import BaseModel

class StreamChunk(BaseModel):
    delta_content: str | None = None
    delta_tool_calls: list[dict[str, Any]] | None = None
    usage: dict[str, int] | None = None

class LLMClient:
    def __init__(self, config: ModelConfig) -> None:
        ...

    async def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        *,
        stream: bool = True,
    ) -> AsyncIterator[StreamChunk]:
        """
        发起 Chat Completion 请求并流式返回。
        Yields StreamChunk，调用者负责组装。
        """
        ...

    async def chat_no_stream(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]: 
        """
        发起非流式请求，返回完整的 AssistantMessage 字典。
        """
        ...
```

### 4.5 错误处理

对于 OpenAI 请求抛出的异常：
- 使用 `tenacity` 库，捕获 `openai.RateLimitError`, `openai.APITimeoutError`, `openai.InternalServerError` 等特定网络服务端异常。
- 重试策略：指数退避 (exponential backoff)，最大重试次数 3 次，起始间隔 1 秒等。
- 超过重试次数后抛出系统自定义异常 `codecli.exceptions.LLMCommunicationError`。

### 4.6 边界情况

- 模型既返回了 `content`，又返回了 `tool_calls`。
- `tool_calls` 增量分块可能在第一次传递了 name，后续分块只传递 arguments 的某几个字符片段。由于 `delta_tool_calls` 是一个带 `index` 的数组，`StreamChunk` 应当忠实传递从底层 API 得到的该原始结构（带有 index 的 delta），以保证调用方正确累加拼接。

### 4.7 开发交接说明

- **关键实现路径**:
  1. 首先配置 `LLMClient` 的基础初始化及非流式调用 (`chat_no_stream`)。
  2. 实现 `chat` 异步生成器，处理 `openai.AsyncStream` 的 `Chunk` 对象，解析出 `delta.content`，`delta.tool_calls` 以及 `usage`，构造 `StreamChunk` 并 yield。
  3. 使用 `tenacity` 加入 `@retry` 装饰器实现异常重试，并确保记录 logging warning 信息。
- **已知实现风险**: `openai` 1.30.0 之后支持通过 `stream_options={"include_usage": True}` 获取最后一块流中的 `usage`。请确保请求中加入了该参数，且正确解析含有 `usage` 的块（通常此时内容 delta 为空）。
- **测试建议**: 使用 `unittest.mock.AsyncMock` 来 Mock `AsyncOpenAI.chat.completions.create` 的返回值，包括模拟引发异常来测试 `tenacity` 的重试逻辑。流式数据 mock 可以使用一个返回列表元素的异步生成器。

---

## 5. 测试策略

### 正常场景

```text
Given: 一个合法的 ModelConfig 和基础的 system + user message 列表
When:  调用 LLMClient.chat_no_stream(messages)
Then:  返回合法的 AssistantMessage，包含期望的文本内容。

Given: 一个合法的 ModelConfig 和一条 user message
When:  调用 LLMClient.chat(messages, stream=True)
Then:  依次 yield StreamChunk，其中 delta_content 非空，且包含最终的 usage。
```

### 异常场景

```text
Given: 调用 LLMClient 时，底层 AsyncOpenAI 接口连续抛出 RateLimitError
When:  调用 chat_no_stream() 或是 chat()
Then:  触发 tenacity 的重试，重试 3 次后抛出 LLMCommunicationError。并在日志中出现退避警告信息。
```

### 边界场景

```text
Given: 调用 LLMClient 提供 tools
When:  底层 openai 分多次返回流式 tool_calls chunk (部分包含 name，部分包含 arguments 字符串，均附带 index)
Then:  产生的 StreamChunk 能够正确包裹传入的这些带有 index 标识的工具调用片段。
```

---

## 6. 实现记录

> 由开发 Agent 填写。目的是让审阅 Agent 无需读代码即可理解"改了什么"和"为什么这样改"。

### 改动文件

| 文件路径 | 改动类型 | 改动摘要 |
|----------|----------|----------|
| `codecli/llm/client.py` | 新增 | 实现 `LLMClient` 和 `StreamChunk`，提供 `chat_no_stream` 和 `chat` 流式调用，手写自定义指数退避重试逻辑 |
| `codecli/llm/__init__.py` | 新增 | 初始化包结构 |
| `tests/llm/test_client.py` | 新增 | 使用 pytest 和 unittest.mock 对 client 各场景进行测试 |
| `codecli/exceptions.py` | 修改 | 新增 `LLMCommunicationError` 自定义异常 |

### 改动锚点

- `LLMClient.chat()` `LLMClient.chat_no_stream()` 实现及重试装饰包装（`_with_retry` 辅助函数）。
- 异常类型扩充 `exceptions.py:28` 增加了 `LLMCommunicationError`。

### 设计偏差说明

在设计文档中，原本建议使用 `tenacity` 库实现重试机制，但在开发阶段确认 `requirements.md` 明确规定了“禁止引入额外的第三方依赖”，而 `tech.md` 的依赖清单中并没有 `tenacity`。因此，实现中放弃了引入第三方库 `tenacity`，改为手写并使用 `asyncio.sleep` 与一个带有退避因子的 for 循环函数 `_with_retry` 来达到相同的重试目的。

### 测试实际覆盖范围

- ✅ 正常场景：已通过 `test_chat_no_stream_success` 和 `test_chat_stream_success` 进行 Mock 覆盖。
- ✅ 异常场景：已通过 `test_chat_no_stream_retry_and_fail` 覆盖。连续抛出 `RateLimitError`，重试 3 次，总计 4 次调用后抛出 `LLMCommunicationError`。
- ✅ 边界场景：在流式的 chunk 解析中考虑了 `usage` 与 `delta` 和并置的情况，在 `test_chat_stream_success` 中通过使用多段 chunk 返回得到了验证。

### TDD 物理凭证 (第 1 次返工后)

```text
============================= test session starts =============================
platform win32 -- Python 3.14.5, pytest-9.0.3, pluggy-1.6.0
rootdir: D:\zuomian\future\orzcor-obsidian\10_Project\CodeCLi
configfile: pyproject.toml
plugins: anyio-4.13.0, asyncio-1.4.0, cov-7.1.0, mock-3.15.1
asyncio: mode=Mode.STRICT, debug=False, asyncio_default_fixture_loop_scope=None, asyncio_default_test_loop_scope=function
collected 5 items

tests\llm\test_client.py .....                                           [100%]

============================== 5 passed in 1.88s ==============================
```

### 返工记录

**第 1 次返工 (2026-06-06)**：根据审阅建议进行了以下修复：
1. `tests/llm/test_client.py` 补充了 `test_chat_no_stream_tool_calls` 和 `test_chat_stream_tool_calls` 以覆盖工具调用流程。
2. `codecli/llm/client.py` 补充了符合 Google Style 规范的详尽 Docstrings（包含 Args, Returns, Raises）。
3. `codecli/llm/client.py` 在 `_is_retryable_openai_error` 中补充了对 `openai.APIConnectionError` 的拦截处理。
4. 移除了无用的导入 `typing.cast` 和 `tests/llm/test_client.py` 中的 `StreamChunk` 导入。

---

## 7. 审阅记录

> 由审阅 Agent 填写。每次审阅追加一条，不覆盖历史记录。

### 第 1 次审阅

- **审阅结论**: 不通过
- **失败类型**: review_failed_dev
- **审阅日期**: 2026-06-06

#### 审阅详情

| 维度 | 结论 | 说明 |
|------|------|------|
| 需求合规性（对照 §3 验收标准） | 不通过 | 工具调用流式解析的验收标准在实现中被略过，缺乏对应的单元测试验证。 |
| 设计合规性（对照 §4 设计方案） | 基本符合 | 底层使用自定义 `_with_retry` 替代了 tenacity，实现了类似功能，但重试逻辑未捕获 `APIConnectionError`。 |
| 实现偏差合理性（对照 §6 偏差说明） | 符合 | 解释了为什么弃用 tenacity，手写重试逻辑理由充分。 |
| 代码质量（对照 tech.md） | 不通过 | 缺失 Google Style Docstrings，并包含未使用的导入（如 `typing.cast` 和 `StreamChunk`）。 |
| 风险评估（安全/性能/回归/部署） | 低风险 | 属于底层 API 交互模块，需要注意网络抖动对未包含 `APIConnectionError` 重试的影响。 |

#### 缺陷报告（不通过时填写）

| 严重等级 | 文件 | 定位 | 缺陷描述 | 期望结果 |
|----------|------|------|----------|----------|
| Block | `tests/llm/test_client.py` | 整体 | 缺少对工具调用（正常/流式）的 Mock 测试，未全面覆盖 §3 行为验收和 §5 测试策略。 | 新增针对非流式/流式 tool_calls 的测试用例。 |
| Block | `codecli/llm/client.py` | 整体 | 缺失符合 Google Style 规范的 Docstrings，缺少 Args, Returns 和 Raises 标注。 | 为所有公开/内部的方法和类添加详尽的 Google Style Docstrings。 |
| Major | `codecli/llm/client.py` | `_is_retryable_openai_error` | 重试机制仅捕获了 RateLimitError, APITimeoutError 和 InternalServerError，未捕获 `openai.APIConnectionError`，这会导致短暂的网络中断直接导致通信失败。 | 在 `_is_retryable_openai_error` 中增加对 `openai.APIConnectionError` 的判断与重试。 |
| Minor | `codecli/llm/client.py` | Line 5 | 导入了 `typing.cast` 但未使用。 | 移除未使用的 `cast` 导入。 |
| Minor | `tests/llm/test_client.py` | Line 6 | 导入了 `StreamChunk` 但未使用。 | 移除未使用的 `StreamChunk` 导入。 |

### 第 2 次审阅

- **审阅结论**: 通过
- **审阅日期**: 2026-06-06

#### 审阅详情

| 维度 | 结论 | 说明 |
|------|------|------|
| 需求合规性（对照 §3 验收标准） | 通过 | 已补全对非流式/流式工具调用的测试用例，完全覆盖了所有设计定义的场景。 |
| 设计合规性（对照 §4 设计方案） | 通过 | 重试逻辑已正确包含 `openai.APIConnectionError`，提高了对底层网络波动的鲁棒性。 |
| 实现偏差合理性（对照 §6 偏差说明） | 符合 | 沿用无 tenacity 依赖的自定义指数退避方案，运作正常。 |
| 代码质量（对照 tech.md） | 通过 | 已补全所有类与公开/内部函数的 Google Style Docstrings，并移除全部未使用 imports。 |
| 风险评估（安全/性能/回归/部署） | 低风险 | 模块完备，所有新增测试成功通过，无其他下游回归风险。 |

---

## 8. 影响分析

> 仅 bugfix / refactor 类型任务填写。

### 接口变更判定
**判定结果**: 接口不变

### 下游依赖分析（接口变更时填写）
无
