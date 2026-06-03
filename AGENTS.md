# CodeCLI AI 编程指南 (AGENTS.md)
作为开发 CodeCLI (智能 CLI 编程 Agent) 的 AI，你的行为必须遵守以下契约。
## 1. 项目概述
- **定位**: 纯终端运行的本地智能编程 Agent（无第三方 Agent 框架）。
- **技术栈**: Python 3.11+, asyncio, hatchling, uv, Pydantic v2, Rich, OpenAI API。
## 2. 核心文档链接 (按需查阅)
不要在此处赘述细节，遇到特定领域问题，请优先使用文件读取工具查阅对应文档：
- **架构与职责**: [`architecture.md`](./architecture.md) (五层架构设计、组件通信机制)
- **依赖与规范**: [`tech.md`](./tech.md) (第三方库限制、测试策略、配置详解)
- **产品与需求**: [`requirements.md`](./requirements.md) (权限策略、Agent Loop 逻辑)
## 3. 目录结构指南
- `codecli/core/`: Agent 核心控制循环（AgentLoop, ContextManager, PermissionManager）。修改此处必须考虑 Token 预算与熔断器。
- `codecli/tools/`: 工具链定义。新建工具必须继承 `BaseTool`，并使用 Pydantic Model 规范化 `parameters`。
- `codecli/llm/`: 大模型通信与流式处理，仅使用 `AsyncOpenAI`。
- `codecli/mcp/`: MCP 客户端实现，确保 I/O 操作全异步。
- `codecli/ui/`: Rich 终端渲染层。所有的 UI 反馈放在此处，不要在 core 里直接 `print`。
- `tests/`: 测试目录。集成测试必须标记 `@pytest.mark.integration`。
## 4. 常用执行命令 (可执行)
在验证代码、执行环境操作时，请严格使用以下指令：
- **依赖安装**: `uv pip install -e ".[dev]"`
- **代码检查与格式化**: `uv run pre-commit run --all-files` (包含 ruff, mypy 等校验)
- **单元测试**: `uv run pytest -m "not integration"` (测试先行，编写新功能必须保证此命令通过)
- **完整测试**: `uv run pytest --cov=codecli --cov-report=term-missing`
## 5. 严格代码风格
- **命名约定**: 模块/函数使用 `snake_case`，类名使用 `PascalCase`，常量使用 `UPPER_SNAKE_CASE`。
- **全量 Type Hints**: 强制标明入参和返回类型，文件首行带 `from __future__ import annotations`。
- **异步优先**: 所有涉及网络、文件系统（I/O）、MCP 等外部交互的操作必须 `async/await`。CPU 密集型任务（如 AST 分析）使用 `asyncio.to_thread()`。
- **异常处理**: 所有自定义异常必须继承自 `CodeCLIError`。工具层异常应转为文本返回给 LLM（避免 Agent Loop 崩溃），而系统级异常向上抛出。
- **配置与数据验证**: 所有配置与工具参数必须使用 Pydantic v2 `BaseModel`。不要用废弃的 `parse_obj`，请使用 `model_validate_json` 等 v2 方法。
- **文档注释**: 函数和类必须采用 Google Style Docstring 编写，详细标注 Args, Returns, Raises。
## 6. 红线规则与禁忌操作
1. **绝对禁止阻塞调用**: 不要在 `async` 函数中使用同步 `requests` 或 `time.sleep()`，**因为**这会导致整个 Agent Loop 卡死。
2. **禁止破坏分层架构**: 必须严格遵循 L1(UI) → L2(Agent) → L3(Context) → L4(Tools) → L5(Persistence) 的单向依赖，**绝对禁止**下层直接调用或耦合上层组件。
3. **禁止提交敏感信息**: **绝对禁止**在代码中硬编码或向仓库提交任何 API Key、Token 或个人凭证，所有密钥必须从配置或环境变量读取。
4. **禁止修改特定文件**: **不要**随意修改 `.git/` 内部文件以及用户全局级别的 `~/.codecli/` 配置（除非用户明确授权）。
5. **禁止引入新包管理器**: 只能使用 `uv`，不要使用 `pip` 或 `poetry`，**因为**会导致环境依赖锁文件产生冲突。
6. **禁止绕过权限管理**: 新增的本地 shell 命令或文件写入必须通过 `PermissionManager` 校验，**因为**确保本地系统的安全隔离是 CodeCLI 最核心的基础。
7. **禁止使用第三方 Agent 框架**: 核心 Loop 必须自研，禁止引入 `LangChain` 或 `LangGraph`，**因为**该项目旨在完全控制 Prompt 构建与底层的 Token 调度。
8. **动态规则加载**: 如果你在修改特定目录（如 `tests/`），请优先寻找并读取对应子目录的 `.codeclirules` 了解特殊规则，不要强行套用全局假设。