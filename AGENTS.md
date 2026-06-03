# CodeCLI AI 编程指南 (AGENTS.md)
作为开发 CodeCLI (智能 CLI 编程 Agent) 的 AI，你的行为必须遵守以下契约。
## 1. 项目概述
- **定位**: 纯终端运行的本地智能编程 Agent（无第三方 Agent 框架）。
- **技术栈**: Python 3.11+, asyncio, hatchling, uv, Pydantic v2, Rich, OpenAI API。
## 2. 核心文档链接 (按需查阅)
不要在此处赘述细节，遇到特定领域问题，请优先使用文件读取工具查阅对应文档：
- **架构与职责**: [architecture.md](./.agents/docs/architecture.md) (五层架构设计、组件通信机制)
- **依赖与规范**: [tech.md](./.agents/docs/tech.md) (第三方库限制、测试策略、配置详解)
- **产品与需求**: [requirements.md](./.agents/docs/requirements.md) (权限策略、Agent Loop 逻辑)
- **多线程协作指引**: [rule-collaboration.md](./.agents/docs/rule-collaboration.md) (分角色多窗口工作流与持久化交接契约)
- **测试实施红线**: [rule-testing.md](./.agents/docs/rule-testing.md) (TDD强制循环、Mock要求与物理凭证验证)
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
2. **禁止引入新包管理器**: 只能使用 `uv`，不要使用 `pip` 或 `poetry`，**因为**会导致环境依赖锁文件产生冲突。
3. **禁止绕过权限管理**: 新增的本地 shell 命令或文件写入必须通过 `PermissionManager` 校验，**因为**确保本地系统的安全隔离是 CodeCLI 最核心的基础。
4. **禁止使用第三方 Agent 框架**: 核心 Loop 必须自研，禁止引入 `LangChain` 或 `LangGraph`，**因为**该项目旨在完全控制 Prompt 构建与底层的 Token 调度。
5. **动态规则加载**: 如果你在修改特定目录（如 `tests/`），请优先寻找并读取对应子目录的 `.codeclirules` 了解特殊规则，不要强行套用全局假设。

## 7. 全局快捷命令 (AI 交互指令)
当你收到以下特定的“斜杠命令”时，必须严格执行对应的流程：

1. **`/push [修改说明]`**
   - **行为**: 将本地所有变动推送到 Git 远程仓库。
   - **流程**:
     - 检查本地是否已配置了远程仓库（`git remote -v`）。
     - 如果**未绑定**：向用户提示“检测到尚未绑定远程仓库，请提供你需要绑定的远程 Git 仓库地址（例如 github/gitlab 链接）”，并在获得地址后执行 `git remote add origin <地址>`。
     - 如果**已绑定**：直接使用该远程仓库。
     - **提交信息**: 如果用户提供了 `[修改说明]`，则使用该说明执行 `git commit -m "[修改说明]"`；如果用户没有提供，请根据本地的 `git status` 和 `git diff` 自动总结出合理的修改说明。
     - 最后执行 `git push`（如果是首次推送，需执行 `git push -u origin <当前分支>`）。

2. **`/pull [分支名]`**
   - **行为**: 从 Git 远程仓库拉取最新的代码到本地。
   - **流程**:
     - 同样先检查本地是否配置了远程仓库。如果没有，则提示用户提供仓库地址并进行绑定。
     - 如果用户提供了 `[分支名]`，则拉取该指定分支（`git pull origin [分支名]`）。
     - 如果用户没有提供，则默认拉取 `main` 分支（`git pull origin main`）。