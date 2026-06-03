# CodeCLI — 构建执行计划 (Build Plan)

> **版本**: v1.0 (MVP)
> **组织方式**: 垂直功能切片 — 每个任务是一个可独立验证的完整功能单元
> **配套文档**: [requirements.md](./requirements.md) · [tech.md](./tech.md) · [architecture.md](./architecture.md)

---

## 执行原则

- **严格限制技术栈**: 不要引入其他文档没定义的新技术选择（坚决遵守 tech.md 约束）
- **串行执行**: 任务按编号顺序执行，每个任务依赖前一个任务已完成
- **任务自验证**: 每个任务完成后需有可运行的验证方式（单元测试 / 手动命令）
- **不破坏已有代码**: 每个新任务在已有基础上扩展，不重写前序任务的成果
- **单任务细节**: 每个任务在执行时会单独生成详细实现规范，本文件只描述任务边界

---

## Phase 0 — 项目骨架

> 目标: 建立一个可运行的空项目，所有后续任务都在这个骨架上扩展。

### T01 · 项目初始化与目录结构搭建

**要做什么**: 创建项目目录骨架、`pyproject.toml`、所有包的 `__init__.py`、`.gitignore`、`README.md`。按 tech.md §7 的源代码目录结构创建全部空模块文件（每个文件只有模块 docstring，无实现代码）。

**任务边界**: 仅限于当前描述的核心功能，不包含未提及的边界处理，禁止引入额外的第三方依赖。

**前置依赖**: 无

**验收标准**: `uv pip install -e ".[dev]"` 成功，`python -m codecli --help` 输出基础帮助信息（哪怕只有一行）。

---

### T02 · 配置系统：Schema 定义与多层加载

**要做什么**: 实现 `AppConfig` 及其所有子配置类（`ModelConfig`、`AgentConfig`、`SecurityConfig`、`UIConfig`、`MemoryConfig`、`EmbeddingConfig`）；实现 `ConfigLoader` 的多层合并逻辑（默认值 → 全局 JSON → 项目 JSON → 环境变量 → CLI 参数），支持 `${ENV_VAR}` 语法解析。

**任务边界**: 仅限于当前描述的核心功能，不包含未提及的边界处理，禁止引入额外的第三方依赖。

**前置依赖**: T01

**验收标准**: 单元测试覆盖多层覆盖优先级；命令行 `codecli --model deepseek-chat` 能正确覆盖默认模型名。

---

### T03 · 自定义异常体系与日志配置

**要做什么**: 在 `exceptions.py` 中实现所有自定义异常类（继承自 `CodeCLIError`）；在 `cli.py` 启动流程中初始化日志系统，配置文件日志轮转到 `~/.codecli/logs/`；实现 `Application` 类的构造函数骨架（各组件暂时 Mock，只验证组装逻辑）。

**任务边界**: 仅限于当前描述的核心功能，不包含未提及的边界处理，禁止引入额外的第三方依赖。

**前置依赖**: T02

**验收标准**: 启动应用后 `~/.codecli/logs/codecli.log` 文件被创建并有内容。

---

## Phase 1 — LLM 基础通信

> 目标: 能和 LLM API 通信，看到流式输出。这是整个项目最核心的一步。

### T04 · LLMClient：OpenAI 兼容 API 封装（流式）

**要做什么**: 实现 `LLMClient` 类，封装 `AsyncOpenAI`；实现流式调用方法，能从 stream chunks 中累积组装出完整的 `AssistantMessage`（包含 `content` 和 `tool_calls` 字段）；实现 API 错误的指数退避重试。

**任务边界**: 仅限于当前描述的核心功能，不包含未提及的边界处理，禁止引入额外的第三方依赖。

**前置依赖**: T03

**验收标准**: 单独调用 `LLMClient.chat()` 发送一条消息，能在终端看到流式文字输出。

---

### T05 · TokenCounter 与 CostCalculator

**要做什么**: 实现基于 tiktoken 的 Token 计数（支持 `cl100k_base` 兜底）；实现内置模型定价表；实现 `CostCalculator.estimate(input_tokens, output_tokens, model)` 返回费用估算；实现 `CostTracker` 累计记录并持久化到 `cost_history.json`。

**任务边界**: 仅限于当前描述的核心功能，不包含未提及的边界处理，禁止引入额外的第三方依赖。

**前置依赖**: T04

**验收标准**: 单元测试验证 Token 计数结果与 tiktoken 直接调用一致；验证费用计算正确。

---

### T06 · 终端 UI 基础层：Console、Renderer、StreamingDisplay

**要做什么**: 创建全局 `Console` 单例；实现 `Renderer`（Markdown 渲染、代码高亮、表格）；实现 `StreamingDisplay`（使用 `Rich.Live` 实时渲染流式文字）；实现 `Spinner` / `Progress` 状态反馈工具函数。

**任务边界**: 仅限于当前描述的核心功能，不包含未提及的边界处理，禁止引入额外的第三方依赖。

**前置依赖**: T05

**验收标准**: 手动运行演示脚本，看到 Markdown 被正确渲染、流式文字逐字出现、Spinner 旋转。

---

### T07 · InputHandler：用户输入与斜杠命令路由

**要做什么**: 实现 `InputHandler`，支持单行/多行输入、Ctrl+C 中断、Ctrl+D 退出、上下箭头历史；实现斜杠命令路由表（`/help`、`/exit`、`/clear` 先实现，其余命令后续各任务中补充）；实现主交互循环 `Application.run()` 的骨架（调用 InputHandler → 路由 → 调用 AgentLoop）。

**任务边界**: 仅限于当前描述的核心功能，不包含未提及的边界处理，禁止引入额外的第三方依赖。

**前置依赖**: T06

**验收标准**: 启动 `codecli`，能输入文字、看到 `/help` 输出、Ctrl+C 不崩溃、Ctrl+D 正常退出。

---

## Phase 2 — 工具基础设施与文件操作

> 目标: Agent 能读写文件，这是编程 Agent 最基础的能力。

### T08 · 工具注册中心与 BaseTool 基类

**要做什么**: 实现 `BaseTool` 抽象基类（含 `name`、`description`、`parameters_schema`、`execute()`、`to_openai_tool()` 方法）；实现 `ToolRegistry`（注册、查找、批量导出 OpenAI schema）；实现工具执行的统一错误捕获包装（工具异常转字符串返回，不中断循环）。

**任务边界**: 仅限于当前描述的核心功能，不包含未提及的边界处理，禁止引入额外的第三方依赖。

**前置依赖**: T07

**验收标准**: 单元测试验证 Pydantic Schema 能正确转换为 OpenAI Function Calling 格式。

---

### T09 · read_file 工具

**要做什么**: 实现 `ReadFileTool`，支持全文读取和行范围读取（`start_line`/`end_line`）；路径规范化（`Path.resolve()`）；结果中包含行号信息；在 `Application` 中注册到 `ToolRegistry`。

**任务边界**: 仅限于当前描述的核心功能，不包含未提及的边界处理，禁止引入额外的第三方依赖。

**前置依赖**: T08

**验收标准**: 单元测试覆盖正常读取、行范围读取、文件不存在三种场景。

---

### T10 · write_file 工具（含备份机制）

**要做什么**: 实现 `WriteFileTool`，支持创建新文件和覆盖已有文件；写入前自动在 `~/.codecli/backups/` 创建带时间戳的备份；创建中间目录；返回写入的字节数和行数。

**任务边界**: 仅限于当前描述的核心功能，不包含未提及的边界处理，禁止引入额外的第三方依赖。

**前置依赖**: T09

**验收标准**: 单元测试验证写入、备份文件存在、目录自动创建三种场景。

---

### T11 · edit_file 工具（Search-and-Replace + Diff 预览）

**要做什么**: 实现 `EditFileTool`，精确查找 `old_content` 并替换为 `new_content`；唯一性校验（多处匹配时返回错误）；替换前生成统一 Diff；实现 `DiffView` 组件在终端渲染红/绿 Diff 并等待用户 Y/n 确认；写入前备份。

**任务边界**: 仅限于当前描述的核心功能，不包含未提及的边界处理，禁止引入额外的第三方依赖。

**前置依赖**: T10

**验收标准**: 单元测试覆盖成功替换、无匹配、多处匹配三种场景；手动验证 Diff 视图渲染效果。

---

### T12 · delete_file 工具与 /undo 命令

**要做什么**: 实现 `DeleteFileTool`，删除前写入备份；实现 `/undo` 斜杠命令，读取最近一次备份清单并还原文件；补充 `InputHandler` 中的 `/undo` 路由。

**任务边界**: 仅限于当前描述的核心功能，不包含未提及的边界处理，禁止引入额外的第三方依赖。

**前置依赖**: T11

**验收标准**: 删除文件 → `/undo` → 文件恢复完整。

---

### T13 · list_directory 与 search_files 工具

**要做什么**: 实现 `ListDirectoryTool`，支持递归和深度限制，自动过滤 `.gitignore` 中的模式；实现 `SearchFilesTool`，调用 ripgrep（或 Python 内置 `re`/`grep` 回退）在文件中搜索文本，支持正则、大小写、文件类型过滤。

**任务边界**: 仅限于当前描述的核心功能，不包含未提及的边界处理，禁止引入额外的第三方依赖。

**前置依赖**: T12

**验收标准**: 在真实项目目录中测试，`.gitignore` 中的文件被正确过滤。

---

## Phase 3 — 权限与安全

> 目标: 所有工具调用通过权限门控，HITL 审批可用。

### T14 · PermissionManager 与 HITL 审批交互

**要做什么**: 实现 `PermissionManager`，包含权限判定的 5 步流程（黑名单 → 已授权 → 白名单 → HITL）；实现 HITL 审批的终端交互（显示操作详情、等待 Y/n/always、超时自动拒绝）；实现会话级授权记录（`PermissionGrant` 存储）；实现路径规范化黑名单检查和命令前缀白名单匹配。

**任务边界**: 仅限于当前描述的核心功能，不包含未提及的边界处理，禁止引入额外的第三方依赖。

**前置依赖**: T13

**验收标准**: 手动测试：读取文件自动放行；写入新路径弹出确认；`~/.ssh` 路径被硬性拒绝；选 always 后后续操作不再询问。

---

### T15 · 将权限检查集成到所有文件工具

**要做什么**: 在 `AgentLoop` 的工具分派路径中集成 `PermissionManager.check()`；为 `read_file`、`write_file`、`edit_file`、`delete_file` 配置对应的权限类型；`/config security` 斜杠子命令可查看当前权限配置。

**任务边界**: 仅限于当前描述的核心功能，不包含未提及的边界处理，禁止引入额外的第三方依赖。

**前置依赖**: T14

**验收标准**: 端到端验证：告诉 Agent "读取 ~/.ssh/config"，被拦截并提示用户审批；用户拒绝后 Agent 收到拒绝消息并放弃该操作。

---

## Phase 4 — Agent Loop 核心

> 目标: 完整的 Agent 控制循环可以运行，能执行一个简单的文件任务。

### T16 · ContextManager：消息队列与 Token 预算

**要做什么**: 实现 `ContextManager`，维护 `messages` 列表；实现 `add_*` 系列方法；实现 `ensure_budget()` 方法（Token 估算 + 触发压缩判断）；实现 `SystemPromptBuilder`，组装基础指令 + 工具定义 + 环境上下文（当前目录、OS、时间）。

**任务边界**: 仅限于当前描述的核心功能，不包含未提及的边界处理，禁止引入额外的第三方依赖。

**前置依赖**: T15

**验收标准**: 单元测试验证消息添加顺序、Token 计数正确、System Prompt 格式正确。

---

### T17 · AgentLoop：基础 ReAct 循环（无熔断）

**要做什么**: 实现 `AgentLoop.run()` 的核心循环：组装消息 → 流式调用 LLM → 解析 tool_calls → 权限检查 → 执行工具 → 注入结果 → 继续循环（stop_reason 为非 tool_use 时退出）；集成 `StreamingDisplay` 实时渲染 LLM 响应；在循环中每步更新状态 Spinner。

**任务边界**: 仅限于当前描述的核心功能，不包含未提及的边界处理，禁止引入额外的第三方依赖。

**前置依赖**: T16

**验收标准**: 输入 "读取 README.md 并告诉我它有多少行"，Agent 能自动调用 `read_file`、看到结果、给出最终答复。

---

### T18 · CircuitBreaker：熔断器（重试 + Token 预算 + 循环检测）

**要做什么**: 实现 `CircuitBreaker` 类，含三种熔断条件：同一工具连续失败 N 次、累计 Token 超预算、最近 N 次动作序列重复；在 `AgentLoop` 中集成熔断检查；熔断时输出失败摘要并交还控制权（不崩溃退出）。

**任务边界**: 仅限于当前描述的核心功能，不包含未提及的边界处理，禁止引入额外的第三方依赖。

**前置依赖**: T17

**验收标准**: 单元测试模拟工具连续失败，验证第 N+1 次触发 `CircuitBreakerError` 且被正确处理。

---

## Phase 5 — 上下文压缩

> 目标: 长任务不会因上下文超出而崩溃，能自动压缩。

### T19 · microcompact：规则化压缩

**要做什么**: 实现 `microcompact()` 函数，对 messages 列表应用规则：截断过长的工具输出（保留前 50 行 + 后 20 行 + 省略提示）、删除已确认的 Diff 预览内容；在 AgentLoop 每轮开始时调用；执行时间目标 < 10ms。

**任务边界**: 仅限于当前描述的核心功能，不包含未提及的边界处理，禁止引入额外的第三方依赖。

**前置依赖**: T18

**验收标准**: 单元测试验证超长工具输出被截断、Token 数下降、关键内容被保留。

---

### T20 · auto_compact：LLM 摘要压缩与 /compact 命令

**要做什么**: 实现 `auto_compact()`，当 Token 超过 `context_window × threshold` 时触发：保留 system message 和最近 N 轮原文，对中间历史调 LLM 生成结构化摘要，用摘要消息替换原始历史；实现 `/compact` 斜杠命令手动触发；在压缩前后向用户展示 Token 变化数字。

**任务边界**: 仅限于当前描述的核心功能，不包含未提及的边界处理，禁止引入额外的第三方依赖。

**前置依赖**: T19

**验收标准**: 构造一个超长 messages 列表（模拟对话），验证压缩后 Token 数显著降低、摘要内容合理。

---

## Phase 6 — Shell 与代码感知工具

> 目标: Agent 能执行命令、分析代码结构。

### T21 · run_command 工具（含权限检查与超时）

**要做什么**: 实现 `RunCommandTool`，使用 `asyncio.create_subprocess_shell` 执行命令；同时捕获 stdout 和 stderr；支持超时取消；实现命令白名单自动放行与危险命令拦截；在 `PermissionManager` 中配置 `execute_command` 权限类型。

**任务边界**: 仅限于当前描述的核心功能，不包含未提及的边界处理，禁止引入额外的第三方依赖。

**前置依赖**: T20

**验收标准**: 手动验证：`git status` 自动放行；`rm -rf /` 触发 HITL 审批；命令超时时被正确取消。

---

### T22 · code_symbols 与 project_structure 工具

**要做什么**: 实现 `CodeSymbolsTool`，对 Python 文件使用标准库 `ast` 提取函数/类/变量符号；对其他语言输出基于行的简单提取（函数定义行）；实现 `ProjectStructureTool`，生成目录树（考虑 `.gitignore` 过滤、深度限制、大目录截断）。

**任务边界**: 仅限于当前描述的核心功能，不包含未提及的边界处理，禁止引入额外的第三方依赖。

**前置依赖**: T21

**验收标准**: 对 CodeCLI 自身项目目录运行，验证输出的目录树和符号列表格式正确。

---

## Phase 7 — 网络访问工具

> 目标: Agent 能获取文档和搜索信息。

### T23 · web_fetch 工具

**要做什么**: 实现 `WebFetchTool`，使用 `httpx.AsyncClient` 获取 URL 内容；按 tech.md 中定义的 `markdownify` 依赖将 HTML 转换为 Markdown；截断过长响应（保留前 N 个字符）；网络访问归类为 `network_access` 权限，始终需要用户审批。

**任务边界**: 仅限于当前描述的核心功能，不包含未提及的边界处理，禁止引入额外的第三方依赖。

**前置依赖**: T22

**验收标准**: 手动告诉 Agent "查看 https://docs.python.org/3/library/asyncio.html"，能看到 HITL 提示、确认后获取到格式化内容。

---

### T24 · web_search 工具

**要做什么**: 实现 `WebSearchTool`，通过可配置的搜索 API（默认使用 DuckDuckGo Lite 无 API Key 方案，或配置 Serper/Brave API Key）返回搜索结果摘要列表；结果格式：标题 + URL + 摘要；同属 `network_access` 权限。

**任务边界**: 仅限于当前描述的核心功能，不包含未提及的边界处理，禁止引入额外的第三方依赖。

**前置依赖**: T23

**验收标准**: 手动搜索 "Python asyncio tutorial"，能返回格式化的搜索结果列表。

---

## Phase 8 — 记忆系统

> 目标: Agent 能跨会话记住项目知识。

### T25 · ProjectMemory：热记忆文件读写

**要做什么**: 实现 `ProjectMemory`，启动时自动查找并读取项目根目录的 `CODECLIMEMORY.md` 和全局 `~/.codeclimemory.md`；注入 System Prompt；实现 `memory_write` 工具，Agent 可向记忆文件追加/更新内容（需用户确认）；`/memory` 斜杠命令展示当前记忆内容。

**任务边界**: 仅限于当前描述的核心功能，不包含未提及的边界处理，禁止引入额外的第三方依赖。

**前置依赖**: T24

**验收标准**: 创建 `CODECLIMEMORY.md` 写入"这个项目使用 Python"，启动后告诉 Agent "这个项目用什么语言"，Agent 不调用任何工具就能回答。

---

### T26 · VectorStore 与 EmbeddingProvider：冷记忆向量库

**要做什么**: 实现 `EmbeddingProvider` 抽象层，默认实现 `OpenAIEmbedding`（调用 OpenAI Embeddings API）；实现 `VectorStore`，封装 Qdrant 内嵌客户端（`QdrantClient(path=...)`），提供 `store()` 和 `search()` 方法；实现 `LocalEmbedding` 可选实现（sentence-transformers）。

**任务边界**: 仅限于当前描述的核心功能，不包含未提及的边界处理，禁止引入额外的第三方依赖。

**前置依赖**: T25

**验收标准**: 单元测试验证向量存入后能被语义搜索到（相似内容比不相关内容得分更高）。

---

### T27 · MemoryManager：记忆检索集成与会话后提取

**要做什么**: 实现 `MemoryManager` 统一接口；在每次用户输入时调用 `search_relevant()` 检索相关冷记忆注入上下文；在会话结束（Ctrl+D）时调用 LLM 从会话中提取关键知识并存入向量库；实现 `memory_search` 工具让 Agent 主动搜索记忆。

**任务边界**: 仅限于当前描述的核心功能，不包含未提及的边界处理，禁止引入额外的第三方依赖。

**前置依赖**: T26

**验收标准**: 会话 1 中解决一个报错 → 退出 → 会话 2 中问类似问题 → 验证历史解决方案被自动检索到。

---

## Phase 9 — 会话持久化与恢复

> 目标: 会话可中断后恢复，历史会话可查看。

### T28 · SessionStore：会话保存与加载

**要做什么**: 实现 `SessionStore`，将完整 `SessionData`（messages + 元数据 + 授权记录）序列化为 JSON 文件；每轮对话后异步自动保存（不阻塞主循环）；实现会话摘要自动生成（调用 LLM 生成 1-2 句话摘要）；应用崩溃时在 `except` 块中触发保存。

**任务边界**: 仅限于当前描述的核心功能，不包含未提及的边界处理，禁止引入额外的第三方依赖。

**前置依赖**: T27

**验收标准**: 中途 Ctrl+C → 重新 `codecli --resume-last` → 对话历史完整恢复。

---

### T29 · /sessions 命令与会话管理 UI

**要做什么**: 实现 `/sessions` 斜杠命令，以表格形式列出历史会话（时间、摘要、Token 消耗、费用）；实现 `codecli --resume <id>` 和 `--resume-last` CLI 参数；实现 `/clear` 命令重置当前会话（保留配置）。

**任务边界**: 仅限于当前描述的核心功能，不包含未提及的边界处理，禁止引入额外的第三方依赖。

**前置依赖**: T28

**验收标准**: 创建多个会话后 `/sessions` 显示列表，选择恢复后对话历史正确。

---

## Phase 10 — MCP 协议

> 目标: 能连接本地和远程 MCP Server，自动发现并使用其工具。

### T30 · MCP 核心协议与 MCPClient

**要做什么**: 实现 MCP JSON-RPC 协议的消息收发（`initialize` → `tools/list` → `tools/call` → `shutdown`）；实现 `MCPClient` 核心类（传输无关层）；实现请求-响应的 ID 匹配（异步等待对应 ID 的响应）。

**任务边界**: 仅限于当前描述的核心功能，不包含未提及的边界处理，禁止引入额外的第三方依赖。

**前置依赖**: T29

**验收标准**: 单元测试 Mock 传输层，验证 `initialize` 握手流程和 `tools/list` 返回解析正确。

---

### T31 · StdioTransport：本地 MCP Server

**要做什么**: 实现 `StdioTransport`，使用 `asyncio.create_subprocess_exec` 启动命令，通过 stdin/stdout 发送/接收 JSON-RPC；实现进程崩溃检测和自动重启（最多 3 次）；实现 `MCPManager`，读取 `mcp.json` 配置并管理 stdio Server 生命周期。

**任务边界**: 仅限于当前描述的核心功能，不包含未提及的边界处理，禁止引入额外的第三方依赖。

**前置依赖**: T30

**验收标准**: 使用 `@modelcontextprotocol/server-filesystem` 作为测试 Server，验证能列出工具并调用 `read_file`。

---

### T32 · SSETransport 与 StreamableHTTPTransport

**要做什么**: 实现 `SSETransport`，使用 `httpx.AsyncClient` 的 `stream` 方法持续读取 SSE 事件；实现 `StreamableHTTPTransport`，按 MCP 最新 HTTP 传输规范发送/接收消息；`MCPManager` 根据配置 `transport` 字段选择对应传输实现。

**任务边界**: 仅限于当前描述的核心功能，不包含未提及的边界处理，禁止引入额外的第三方依赖。

**前置依赖**: T31

**验收标准**: 对 SSE 传输使用一个公开的测试 MCP SSE Server 验证连通性。

---

### T33 · MCPToolAdapter：MCP 工具注册到 ToolRegistry

**要做什么**: 实现 `MCPToolAdapter`，将 MCP 工具定义（name、description、inputSchema）适配为 `BaseTool` 接口；工具名统一前缀为 `mcp_<server_name>_<tool_name>`；在 MCPManager 连接后自动将所有工具注册到 `ToolRegistry`；`/mcp` 斜杠命令显示 MCP Server 状态和已注册工具列表。

**任务边界**: 仅限于当前描述的核心功能，不包含未提及的边界处理，禁止引入额外的第三方依赖。

**前置依赖**: T32

**验收标准**: 连接 `@modelcontextprotocol/server-filesystem` 后，`/tools` 命令能看到 `mcp_filesystem_read_file` 等工具；告诉 Agent 使用 MCP 工具读取文件，能成功调用。

---

## Phase 11 — 成本监控 UI 完善

> 目标: Token 消耗和费用信息对用户完全透明。

### T34 · Token/费用实时显示与 /cost 命令

**要做什么**: 在每次 LLM 响应后，在终端底部渲染本轮 `Input/Output/Total Tokens` 和预估费用；在压缩后渲染压缩前后 Token 对比；实现 `/cost` 斜杠命令，展示当前会话累计和历史统计（按天/月汇总）；会话结束时显示会话总费用摘要。

**任务边界**: 仅限于当前描述的核心功能，不包含未提及的边界处理，禁止引入额外的第三方依赖。

**前置依赖**: T33

**验收标准**: 完成一次对话后 `/cost` 显示合理的 Token 数和费用估算；历史费用 JSON 文件被正确更新。

---

## Phase 12 — 端到端集成与打磨

> 目标: 系统作为整体工作良好，边界情况被处理。

### T35 · 信号处理与优雅关闭

**要做什么**: 实现 `SIGINT`（Ctrl+C）处理：若在等待 LLM → 取消当前请求 + 保留上下文；若在执行工具 → 终止工具 + 通知 LLM；实现 `SIGTERM` / `Ctrl+D` 优雅关闭：保存会话 → 提取记忆 → 关闭 MCP Servers → 显示统计 → 退出。

**任务边界**: 仅限于当前描述的核心功能，不包含未提及的边界处理，禁止引入额外的第三方依赖。

**前置依赖**: T34

**验收标准**: 各种时机按 Ctrl+C 不产生崩溃；Ctrl+D 后会话文件被正确保存。

---

### T36 · Linter 预检集成到文件写入工具

**要做什么**: 在 `WriteFileTool` 和 `EditFileTool` 写入完成后，若文件扩展名匹配（`.py`、`.js`、`.ts`），自动运行对应 linter（`ruff check`、`eslint`）；linter 报错作为工具结果的附加信息返回给 LLM；linter 未安装时静默跳过（不报错）。

**任务边界**: 仅限于当前描述的核心功能，不包含未提及的边界处理，禁止引入额外的第三方依赖。

**前置依赖**: T35

**验收标准**: 写入有语法错误的 Python 文件，linter 报错出现在工具结果中，Agent 能看到并尝试修复。

---

### T37 · /config 命令与运行时配置查看

**要做什么**: 实现 `/config` 斜杠命令，以格式化表格展示当前生效的配置（模型、安全策略、记忆路径等）；实现 `/model <name>` 运行时切换模型（更新 `LLMClient` 实例，不重启应用）；敏感字段（API Key）仅显示前 8 位。

**任务边界**: 仅限于当前描述的核心功能，不包含未提及的边界处理，禁止引入额外的第三方依赖。

**前置依赖**: T36

**验收标准**: 运行 `/config` 看到配置表；`/model deepseek-chat` 后下一次 LLM 调用使用新模型。

---

### T38 · 跨平台适配与路径处理

**要做什么**: 审查所有文件路径处理，使用 `pathlib.Path` 替代字符串拼接；Windows 路径分隔符兼容；Shell 命令在 Windows 使用 `cmd.exe`/PowerShell，在 Unix 使用 `bash`/`sh`；测试在 Windows、macOS、Linux 三平台的基本功能。

**任务边界**: 仅限于当前描述的核心功能，不包含未提及的边界处理，禁止引入额外的第三方依赖。

**前置依赖**: T37

**验收标准**: 在 Windows 和 Unix 系统各执行 `codecli -m "列出当前目录的文件"` 成功。

---

### T39 · 完整端到端测试场景

**要做什么**: 编写覆盖以下完整场景的集成测试（使用 Mock LLM）：(1) 从零创建一个 Python 函数并补充测试 (2) 读取报错日志并自动修复代码 (3) 会话中断后恢复并继续任务 (4) MCP 工具调用完整链路；补充各模块的单元测试覆盖率至 80% 以上。

**任务边界**: 仅限于当前描述的核心功能，不包含未提及的边界处理，禁止引入额外的第三方依赖。

**前置依赖**: T38

**验收标准**: `pytest --cov=codecli` 输出覆盖率报告 ≥ 80%；3 个集成测试全部通过。

---

### T40 · 文档与发布准备

**要做什么**: 完善 `README.md`（安装指南、快速上手、配置说明、截图）；`pyproject.toml` 完善包元数据；验证 `pip install .` 安装后 `codecli` 命令可用；验证 requirements.md §8 的全部验收标准已满足。

**任务边界**: 仅限于当前描述的核心功能，不包含未提及的边界处理，禁止引入额外的第三方依赖。

**前置依赖**: T39

**验收标准**: 在全新虚拟环境中 `pip install .` 后运行 `codecli --help` 成功；逐条检查验收标准清单。

---

## 任务依赖关系

```
T01 → T02 → T03
              │
              ├──→ T04 → T05
              │         │
              │         └──→ T06 → T07
              │                     │
              │              ┌──────┘
              │              │
              │         T08 → T09 → T10 → T11 → T12 → T13
              │                                          │
              │         T14 → T15 ──────────────────────┘
              │                │
              │                ▼
              │         T16 → T17 → T18
              │                │
              │          ┌─────┘
              │          │
              │    T19 → T20
              │          │
              │    T21 → T22 → T23 → T24
              │                          │
              │    T25 → T26 → T27 ──────┘
              │                │
              │    T28 → T29 ──┘
              │          │
              │    T30 → T31 → T32 → T33
              │                          │
              │    T34 ──────────────────┘
              │          │
              └──→ T35 → T36 → T37 → T38 → T39 → T40
```

**关键路径**: T01 → T02 → T03 → T04 → T08 → T09~T13 → T14~T15 → T16 → T17 → T40

---

## 任务统计

| Phase | 任务数 | 核心能力 |
|-------|--------|----------|
| Phase 0 · 骨架 | 3 (T01–T03) | 可运行空项目 + 配置系统 |
| Phase 1 · LLM 通信 | 4 (T04–T07) | 能和 LLM 对话 + 看到流式输出 |
| Phase 2 · 文件工具 | 6 (T08–T13) | 完整的文件读写操作能力 |
| Phase 3 · 权限安全 | 2 (T14–T15) | HITL 审批机制 |
| Phase 4 · Agent Loop | 3 (T16–T18) | 完整 ReAct 循环 + 熔断 |
| Phase 5 · 上下文压缩 | 2 (T19–T20) | 长任务不崩溃 |
| Phase 6 · Shell + 代码感知 | 2 (T21–T22) | 执行命令 + 分析代码 |
| Phase 7 · 网络访问 | 2 (T23–T24) | 获取文档和搜索 |
| Phase 8 · 记忆系统 | 3 (T25–T27) | 跨会话记忆 |
| Phase 9 · 会话持久化 | 2 (T28–T29) | 中断恢复 |
| Phase 10 · MCP 协议 | 4 (T30–T33) | 接入 MCP 工具生态 |
| Phase 11 · 成本监控 | 1 (T34) | 费用透明 |
| Phase 12 · 集成打磨 | 6 (T35–T40) | 生产级质量 |
| **合计** | **40 个任务** | **完整 MVP** |
