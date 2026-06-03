# CodeCLI — 系统架构文档 (Architecture Specification)

> **版本**: v1.0 (MVP)
> **创建日期**: 2026-06-02
> **目标读者**: 编程 Agent / 开发者
> **配套文档**: [requirements.md](./requirements.md) · [tech.md](./tech.md)

---

## 1. 架构概览

### 1.1 设计哲学

- **模型驱动**: Agent 的所有行为决策由 LLM 自主完成，框架仅负责执行、管道控制与安全拦截
- **严格分层**: 各层级通过明确接口通信，禁止跨层直接调用
- **依赖注入**: 组件间通过构造函数注入依赖，不使用 DI 框架，便于测试与替换
- **异步优先**: 所有 I/O 操作使用 async/await，框架层不阻塞事件循环
- **自研零框架**: 不依赖 LangChain、LangGraph 等 Agent 框架，核心逻辑完全自研

### 1.2 五层架构

```
┌──────────────────────────────────────────────────────────────────┐
│                    Layer 1: 交互与安全层                          │
│                  (Interaction & Security Layer)                   │
│                                                                  │
│  ┌──────────┐  ┌──────────┐  ┌───────────┐  ┌───────────────┐  │
│  │ Console  │  │ Renderer │  │ Streaming │  │  Permission   │  │
│  │ (输入)   │  │ (渲染)   │  │ Display   │  │  Manager      │  │
│  └──────────┘  └──────────┘  └───────────┘  └───────────────┘  │
├──────────────────────────────────────────────────────────────────┤
│                    Layer 2: 中枢控制层                            │
│                  (Agent Loop Core Layer)                          │
│                                                                  │
│  ┌────────────────────────────────────────────────────────────┐  │
│  │                     Agent Loop                             │  │
│  │  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐  │  │
│  │  │ LLM Call │  │ Tool     │  │ Error    │  │ Circuit  │  │  │
│  │  │ (流式)   │  │ Dispatch │  │ Recovery │  │ Breaker  │  │  │
│  │  └──────────┘  └──────────┘  └──────────┘  └──────────┘  │  │
│  └────────────────────────────────────────────────────────────┘  │
├──────────────────────────────────────────────────────────────────┤
│                    Layer 3: 上下文管理层                          │
│                  (Context Management Layer)                       │
│                                                                  │
│  ┌──────────┐  ┌──────────┐  ┌───────────┐  ┌───────────────┐  │
│  │ Context  │  │ Token    │  │ Compaction│  │ System Prompt │  │
│  │ Manager  │  │ Counter  │  │ Pipeline  │  │ Builder       │  │
│  └──────────┘  └──────────┘  └───────────┘  └───────────────┘  │
├──────────────────────────────────────────────────────────────────┤
│                    Layer 4: 能力供应层                            │
│                  (Tool Provider Layer)                            │
│                                                                  │
│  ┌──────────┐  ┌──────────┐  ┌───────────┐  ┌───────────────┐  │
│  │ Tool     │  │ Built-in │  │ MCP       │  │ Embedding     │  │
│  │ Registry │  │ Tools    │  │ Client    │  │ Provider      │  │
│  └──────────┘  └──────────┘  └───────────┘  └───────────────┘  │
├──────────────────────────────────────────────────────────────────┤
│                    Layer 5: 持久化层                              │
│                  (Persistence Layer)                              │
│                                                                  │
│  ┌──────────┐  ┌──────────┐  ┌───────────┐  ┌───────────────┐  │
│  │ Session  │  │ Config   │  │ Memory    │  │ Cost          │  │
│  │ Store    │  │ Loader   │  │ Store     │  │ Tracker       │  │
│  └──────────┘  └──────────┘  └───────────┘  └───────────────┘  │
└──────────────────────────────────────────────────────────────────┘
```

### 1.3 层间依赖规则

```
Layer 1 (交互与安全)  ──依赖──→  Layer 2 (Agent Loop)
Layer 2 (Agent Loop)  ──依赖──→  Layer 3 (上下文管理)
Layer 2 (Agent Loop)  ──依赖──→  Layer 4 (能力供应)
Layer 3 (上下文管理)  ──依赖──→  Layer 5 (持久化)
Layer 4 (能力供应)    ──依赖──→  Layer 5 (持久化)
```

**禁止的依赖方向**:
- ❌ 下层不得依赖上层（如 Tool 不得直接调用 Console 渲染）
- ❌ 同层组件间不得直接耦合（如 MCP Client 不得直接调用 Built-in Tools）
- ❌ 跨层跳跃依赖（如 Layer 1 不得直接操作 Layer 5）

**允许的例外**:
- Layer 4 的工具执行结果需要通过回调/事件通知 Layer 1 进行 UI 渲染（通过 Layer 2 中转）
- Layer 5 的 ConfigLoader 被所有层读取（只读依赖，配置作为值对象传递）

### 1.4 核心数据流转 (状态共享与 API 请求)

1. **全局状态共享**:
   - 核心状态集中在 `ContextManager`（维护 `messages` 列表、Token 计数）。
   - 禁止各组件各自维护状态副本。所有对 LLM 上下文的修改必须通过 `ContextManager` 的方法。
2. **LLM API 请求发起**:
   - `AgentLoop` 负责决策循环。当需要与 LLM 交互时，`AgentLoop` 从 `ContextManager` 获取完整 messages，调用 `LLMClient.chat()` 发起请求。
3. **副作用与 I/O**:
   - 所有文件读写、网络请求通过 `Layer 4 (Tool Provider)` 执行。工具执行结果由 `AgentLoop` 捕获并回注到 `ContextManager`。

---

## 2. 组件编排与应用启动

### 2.1 Application 组合根

所有组件在 `Application` 类中统一创建和组装，作为整个应用的"组合根"（Composition Root）。

```python
# codecli/app.py

class Application:
    """应用组合根 — 统一初始化并组装所有组件"""

    def __init__(self, config: AppConfig) -> None:
        self.config = config

        # Layer 5: 持久化层
        self.session_store = SessionStore(config.session_dir)
        self.cost_tracker = CostTracker(config.cost_history_path)
        self.vector_store = VectorStore(config.memory.vector_db_path)

        # Layer 4: 能力供应层
        self.embedding_provider = EmbeddingProvider(config.memory.embedding)
        self.tool_registry = ToolRegistry()
        self.mcp_manager = MCPManager(config.mcp)
        self._register_builtin_tools()

        # Layer 3: 上下文管理层
        self.token_counter = TokenCounter(config.model.name)
        self.memory_manager = MemoryManager(
            project_memory=ProjectMemory(config.memory.project_memory_file),
            vector_store=self.vector_store,
            embedding_provider=self.embedding_provider,
        )
        self.compaction = CompactionPipeline(
            token_counter=self.token_counter,
            llm_client=self._create_llm_client(),
            threshold=config.agent.auto_compact_threshold,
        )
        self.context_manager = ContextManager(
            token_counter=self.token_counter,
            compaction=self.compaction,
            memory_manager=self.memory_manager,
        )
        self.prompt_builder = SystemPromptBuilder(
            config=config,
            tool_registry=self.tool_registry,
            memory_manager=self.memory_manager,
        )

        # Layer 2: 中枢控制层
        self.llm_client = self._create_llm_client()
        self.permission_manager = PermissionManager(config.security)
        self.agent_loop = AgentLoop(
            llm_client=self.llm_client,
            tool_registry=self.tool_registry,
            context_manager=self.context_manager,
            permission_manager=self.permission_manager,
            prompt_builder=self.prompt_builder,
            cost_tracker=self.cost_tracker,
            config=config.agent,
        )

        # Layer 1: 交互层
        self.console = Console()
        self.renderer = Renderer(self.console)
        self.streaming_display = StreamingDisplay(self.console)
        self.input_handler = InputHandler(self.console)

    async def run(self) -> None:
        """启动应用主循环"""
        ...
```

### 2.2 启动流程时序

```
cli.py main()
  │
  ├─1─→ 解析命令行参数
  │
  ├─2─→ ConfigLoader.load()
  │       ├── 加载默认配置
  │       ├── 加载全局配置 (~/.codecli/config.json)
  │       ├── 加载项目配置 (.codecli/config.json)
  │       ├── 合并环境变量 (CODECLI_*)
  │       └── 合并命令行参数 → AppConfig
  │
  ├─3─→ Application(config) 创建
  │       ├── 初始化持久化层组件
  │       ├── 初始化能力供应层组件
  │       │     ├── 注册内置工具
  │       │     └── 加载 MCP 配置（懒启动）
  │       ├── 初始化上下文管理层组件
  │       │     ├── 加载项目记忆 (CODECLIMEMORY.md)
  │       │     └── 初始化向量库连接
  │       └── 初始化中枢控制层 & 交互层
  │
  ├─4─→ 检查是否恢复会话 (--resume)
  │       ├── 是 → SessionStore.load() → 恢复 messages
  │       └── 否 → 创建新会话
  │
  ├─5─→ SystemPromptBuilder.build()
  │       ├── 基础系统指令
  │       ├── 项目记忆 (CODECLIMEMORY.md)
  │       ├── 用户自定义规则 (.codeclirules)
  │       ├── 工具定义列表
  │       └── 环境上下文 (cwd, OS, etc.)
  │
  └─6─→ 进入主交互循环
          ├── InputHandler.read() → 用户输入
          ├── 斜杠命令? → 执行命令 → continue
          └── 普通输入 → AgentLoop.run(user_message) → 渲染响应
```

### 2.3 依赖注入图

```mermaid
graph TD
    App["Application<br/>(组合根)"]

    subgraph "Layer 5 — 持久化"
        SS["SessionStore"]
        CT["CostTracker"]
        VS["VectorStore"]
        CL["ConfigLoader"]
    end

    subgraph "Layer 4 — 能力供应"
        TR["ToolRegistry"]
        BT["Built-in Tools"]
        MCP["MCPManager"]
        MTA["MCPToolAdapter"]
        EP["EmbeddingProvider"]
    end

    subgraph "Layer 3 — 上下文管理"
        CM["ContextManager"]
        TC["TokenCounter"]
        CP["CompactionPipeline"]
        MM["MemoryManager"]
        PM["ProjectMemory"]
        SPB["SystemPromptBuilder"]
    end

    subgraph "Layer 2 — 中枢控制"
        AL["AgentLoop"]
        PER["PermissionManager"]
        LLM["LLMClient"]
    end

    subgraph "Layer 1 — 交互"
        CON["Console"]
        REN["Renderer"]
        SD["StreamingDisplay"]
        IH["InputHandler"]
    end

    App --> AL
    App --> CON

    AL -->|"调用 LLM"| LLM
    AL -->|"分派工具"| TR
    AL -->|"管理上下文"| CM
    AL -->|"权限检查"| PER
    AL -->|"组装 Prompt"| SPB
    AL -->|"记录费用"| CT

    CM --> TC
    CM --> CP
    CM --> MM
    CP -->|"摘要压缩"| LLM

    SPB --> TR
    SPB --> MM

    MM --> PM
    MM --> VS
    MM --> EP

    TR --> BT
    TR --> MTA
    MTA --> MCP

    SD -->|"渲染流式输出"| CON
    REN -->|"渲染 Markdown/Diff"| CON
```

---

## 3. 核心组件详细设计

### 3.1 AgentLoop — 中枢控制器

**职责**: 驱动整个 Agent 的"思考-行动-观察"循环，协调 LLM 调用、工具执行和上下文管理。

**文件**: `codecli/core/agent_loop.py`

#### 3.1.1 类接口

```python
class AgentLoop:
    """Agent 核心控制循环"""

    def __init__(
        self,
        llm_client: LLMClient,
        tool_registry: ToolRegistry,
        context_manager: ContextManager,
        permission_manager: PermissionManager,
        prompt_builder: SystemPromptBuilder,
        cost_tracker: CostTracker,
        config: AgentConfig,
    ) -> None: ...

    async def run(self, user_message: str) -> str:
        """处理一次用户输入，驱动完整的 Agent Loop 直到任务完成。

        Args:
            user_message: 用户输入的消息文本。

        Returns:
            Agent 的最终文本响应。

        Raises:
            TokenBudgetExceededError: Token 预算超限。
            CircuitBreakerError: 触发熔断（连续失败或循环检测）。
        """

    async def _execute_loop(self) -> AssistantMessage:
        """内部循环：压缩 → LLM 调用 → 解析 → 执行工具 → 回注结果"""

    async def _dispatch_tool(self, tool_call: ToolCall) -> ToolResult:
        """分派单个工具调用：权限检查 → 执行 → 结果封装"""

    def _check_circuit_breaker(self) -> None:
        """检查熔断条件：Token 预算、重试次数、循环检测"""
```

#### 3.1.2 状态机

```
                    ┌──────────────────┐
                    │   IDLE           │
                    │  (等待用户输入)   │
                    └────────┬─────────┘
                             │ user_message
                             ▼
                    ┌──────────────────┐
              ┌────→│   COMPACTING     │
              │     │  (上下文压缩)     │
              │     └────────┬─────────┘
              │              │
              │              ▼
              │     ┌──────────────────┐
              │     │   CALLING_LLM    │
              │     │  (调用 LLM API)   │
              │     └────────┬─────────┘
              │              │
              │              ▼
              │     ┌──────────────────┐
              │     │   PARSING        │◄─────────────────┐
              │     │  (解析响应)       │                   │
              │     └───┬──────────┬───┘                   │
              │         │          │                        │
              │    text_only    tool_calls                  │
              │         │          │                        │
              │         ▼          ▼                        │
              │    ┌─────────┐ ┌──────────────────┐        │
              │    │ DONE    │ │ CHECKING_PERM    │        │
              │    │ (完成)  │ │ (权限检查)        │        │
              │    └─────────┘ └───┬──────────┬───┘        │
              │                    │          │             │
              │               approved    denied           │
              │                    │          │             │
              │                    ▼          ▼             │
              │            ┌───────────┐ ┌──────────┐      │
              │            │ EXECUTING │ │ HITL     │      │
              │            │ TOOL      │ │ APPROVAL │      │
              │            └─────┬─────┘ └────┬─────┘      │
              │                  │             │            │
              │                  ▼             ▼            │
              │            ┌──────────────────────┐        │
              └────────────│   INJECTING_RESULTS  │────────┘
                           │  (注入工具结果)        │
                           └──────────────────────┘

  熔断条件触发时：任意状态 ──→ CIRCUIT_BROKEN ──→ DONE (强制退出)
```

#### 3.1.3 熔断器设计

```python
class CircuitBreaker:
    """熔断器 — 防止 Agent 无限循环或费用失控"""

    def __init__(self, config: AgentConfig) -> None:
        self.max_retries = config.max_retries           # 同一工具连续失败上限
        self.token_budget = config.token_budget          # 单任务 Token 上限
        self.loop_threshold = config.loop_detection_threshold  # 循环检测阈值

        self._retry_counter: dict[str, int] = {}        # tool_name → 连续失败次数
        self._action_history: list[str] = []             # 最近 N 次动作序列
        self._total_tokens: int = 0                      # 累计 Token 消耗

    def record_tool_success(self, tool_name: str) -> None:
        """工具成功，重置该工具的失败计数"""
        self._retry_counter[tool_name] = 0

    def record_tool_failure(self, tool_name: str) -> None:
        """工具失败，递增计数并检查是否触发熔断"""
        self._retry_counter[tool_name] = self._retry_counter.get(tool_name, 0) + 1
        if self._retry_counter[tool_name] >= self.max_retries:
            raise CircuitBreakerError(f"Tool '{tool_name}' failed {self.max_retries} times")

    def record_tokens(self, input_tokens: int, output_tokens: int) -> None:
        """记录 Token 消耗，检查预算"""
        self._total_tokens += input_tokens + output_tokens
        if self._total_tokens > self.token_budget:
            raise TokenBudgetExceededError(
                f"Token budget exceeded: {self._total_tokens}/{self.token_budget}"
            )

    def check_loop(self, action: str) -> None:
        """检测重复动作循环"""
        self._action_history.append(action)
        if len(self._action_history) >= self.loop_threshold * 2:
            recent = self._action_history[-self.loop_threshold:]
            previous = self._action_history[-self.loop_threshold * 2:-self.loop_threshold]
            if recent == previous:
                raise CircuitBreakerError("Loop detected: repeating same actions")
```

---

### 3.2 ContextManager — 上下文管理器

**职责**: 管理发送给 LLM 的消息列表，控制 Token 预算，协调压缩管道和记忆检索。

**文件**: `codecli/core/context_manager.py`

#### 3.2.1 类接口

```python
class ContextManager:
    """上下文管理器 — 消息队列维护 & Token 预算控制"""

    def __init__(
        self,
        token_counter: TokenCounter,
        compaction: CompactionPipeline,
        memory_manager: MemoryManager,
    ) -> None:
        self._messages: list[dict[str, Any]] = []
        self._token_counter = token_counter
        self._compaction = compaction
        self._memory_manager = memory_manager

    @property
    def messages(self) -> list[dict[str, Any]]:
        """当前消息列表（只读视图）"""

    @property
    def token_count(self) -> int:
        """当前消息列表的估算 Token 数"""

    def add_system_message(self, content: str) -> None:
        """设置系统消息（始终在列表首位）"""

    def add_user_message(self, content: str) -> None:
        """添加用户消息"""

    def add_assistant_message(self, message: dict[str, Any]) -> None:
        """添加助手消息（可能包含 tool_calls）"""

    def add_tool_results(self, results: list[dict[str, Any]]) -> None:
        """添加工具执行结果"""

    async def ensure_budget(self, model_context_window: int) -> None:
        """确保上下文在 Token 预算内，必要时触发压缩"""

    async def compact(self) -> CompactionResult:
        """手动触发上下文压缩"""

    def restore(self, messages: list[dict[str, Any]]) -> None:
        """从持久化数据恢复消息列表"""
```

#### 3.2.2 消息生命周期

```
用户输入 "为 utils.py 添加单元测试"
    │
    ▼
messages = [
  {role: "system", content: "<系统指令+记忆+工具定义>"},    ← 启动时组装
  {role: "user", content: "为 utils.py 添加单元测试"},     ← 新增
]
    │
    ▼ LLM 返回 tool_calls: [read_file("utils.py")]
    │
messages = [
  {role: "system", ...},
  {role: "user", content: "为 utils.py ..."},
  {role: "assistant", tool_calls: [read_file(...)]},       ← 新增
  {role: "tool", tool_call_id: "...", content: "<文件内容>"},← 新增
]
    │
    ▼ LLM 返回 tool_calls: [write_file("test_utils.py", ...)]
    │
messages = [
  {role: "system", ...},
  {role: "user", ...},
  {role: "assistant", tool_calls: [read_file(...)]},
  {role: "tool", content: "<文件内容>"},
  {role: "assistant", tool_calls: [write_file(...)]},      ← 新增
  {role: "tool", content: "File written successfully"},     ← 新增
]
    │
    ▼ LLM 返回纯文本响应（任务完成）
    │
messages = [
  ...,
  {role: "assistant", content: "已创建 test_utils.py ..."},← 新增（最终响应）
]
    │
    ▼ 会话保存
    │
SessionStore.save(session_id, messages, metadata)
```

---

### 3.3 CompactionPipeline — 压缩管道

**职责**: 在上下文接近 Token 上限时，通过规则化截断和 LLM 摘要两阶段压缩消息。

**文件**: `codecli/core/compaction.py`

#### 3.3.1 两阶段压缩

```
原始 messages (150k tokens)
        │
        ▼
┌─────────────────────────┐
│ Stage 1: microcompact   │  ← 每轮循环都执行（< 10ms）
│                         │
│ • 截断过长工具输出       │
│   (保留前 50 行 + 后 20 行 + "... truncated ...")
│ • 删除已确认的 Diff      │
│ • 合并连续同类消息       │
└────────┬────────────────┘
         │
         ▼
   120k tokens (估算)
         │
         ▼ 是否 > threshold (context_window × 0.7)?
         │
    ┌────┴────┐
    │ 否      │ 是
    │ (跳过)  │
    │         ▼
    │  ┌─────────────────────────┐
    │  │ Stage 2: auto_compact   │  ← 仅在超限时触发
    │  │                         │
    │  │ 1. 保留 system message  │
    │  │ 2. 保留最近 N 轮原文    │
    │  │ 3. 对中间历史调 LLM     │
    │  │    生成结构化摘要        │
    │  │ 4. 用摘要替换原文       │
    │  └────────┬────────────────┘
    │           │
    └───────────┘
         │
         ▼
   最终 messages (60k tokens)
```

#### 3.3.2 摘要消息格式

```python
# auto_compact 生成的摘要消息结构
{
    "role": "user",
    "content": """<context-summary>
## 已完成的任务
- 读取了 utils.py 的内容（150 行 Python 工具函数）
- 分析了代码结构：包含 5 个函数（parse_config, validate_input, ...）

## 关键决策
- 用户要求使用 pytest 风格编写测试
- 每个函数至少 3 个测试用例

## 当前进度
- test_utils.py 已创建，包含 test_parse_config 和 test_validate_input
- 还需为 format_output, merge_dicts, retry_with_backoff 编写测试

## 待处理
- 用户提到 retry_with_backoff 有已知 bug，需要先修复再测试
</context-summary>"""
}
```

---

### 3.4 PermissionManager — 权限管理器

**职责**: 判断工具调用是否需要人工审批，管理授权记录。

**文件**: `codecli/core/permission.py`

#### 3.4.1 权限判定流程

```
tool_call 到达
    │
    ▼
┌─────────────────────┐
│ 1. 识别权限类别      │
│    read_file         │
│    write_file        │
│    execute_command   │
│    network_access    │
└────────┬────────────┘
         │
         ▼
┌─────────────────────┐     ┌──────────┐
│ 2. 检查路径黑名单    │────→│ DENY     │  (如 ~/.ssh)
└────────┬────────────┘     └──────────┘
         │ 通过
         ▼
┌─────────────────────┐     ┌──────────┐
│ 3. 检查已授权记录    │────→│ ALLOW    │  (已在本次会话中授权)
└────────┬────────────┘     └──────────┘
         │ 未找到
         ▼
┌─────────────────────┐     ┌──────────┐
│ 4. 检查白名单规则    │────→│ ALLOW    │  (如 read_file 默认允许)
│    (配置+命令白名单) │     └──────────┘
└────────┬────────────┘
         │ 不在白名单
         ▼
┌─────────────────────┐
│ 5. 需要 HITL 审批    │
│    显示操作详情       │
│    等待 [Y/n/always] │
└───┬─────────┬───────┘
    │         │
  Y/always    n
    │         │
    ▼         ▼
┌────────┐ ┌──────────┐
│ ALLOW  │ │ DENY     │
│(记录授权)│ │(返回拒绝) │
└────────┘ └──────────┘
```

#### 3.4.2 授权存储

```python
class PermissionGrant:
    """单条授权记录"""
    action: PermissionAction          # read_file | write_file | execute_command | network_access
    target: str                       # 路径或命令前缀
    scope: PermissionScope            # ONCE | SESSION
    granted_at: datetime

class PermissionManager:
    """权限管理器"""

    def __init__(self, config: SecurityConfig) -> None:
        self._config = config
        self._session_grants: list[PermissionGrant] = []  # 本次会话的授权记录

    def check(self, tool_call: ToolCall) -> PermissionDecision:
        """判断工具调用的权限状态: ALLOW / DENY / NEED_APPROVAL"""

    def grant(self, action: PermissionAction, target: str, scope: PermissionScope) -> None:
        """记录一条授权"""

    def is_path_blocked(self, path: str) -> bool:
        """检查路径是否在黑名单中"""

    def is_command_whitelisted(self, command: str) -> bool:
        """检查命令是否在白名单中（前缀匹配）"""
```

---

### 3.5 ToolRegistry — 工具注册中心

**职责**: 统一管理所有工具（内置 + MCP），提供工具发现、查找和 OpenAI Schema 生成。

**文件**: `codecli/tools/registry.py`

#### 3.5.1 工具注册架构

```
                    ToolRegistry
                   ┌────────────────────────┐
                   │ _tools: dict[str, BaseTool]  │
                   │                        │
                   │ register(tool)         │
                   │ get(name) → BaseTool   │
                   │ to_openai_tools()      │
                   └───────────┬────────────┘
                               │
            ┌──────────────────┼──────────────────┐
            │                  │                   │
     ┌──────┴──────┐  ┌───────┴───────┐  ┌───────┴───────┐
     │  Built-in   │  │  Built-in     │  │ MCPTool       │
     │  ReadFile   │  │  RunCommand   │  │ Adapter       │
     │  (BaseTool) │  │  (BaseTool)   │  │ (BaseTool)    │
     └─────────────┘  └───────────────┘  └───────┬───────┘
                                                  │
                                           ┌──────┴──────┐
                                           │ MCPClient   │
                                           │ (transport) │
                                           └─────────────┘
```

#### 3.5.2 工具 → LLM 的数据转换

```python
# BaseTool 的 Pydantic Schema 自动转换为 OpenAI Function Calling 格式

# 开发者定义工具参数：
class EditFileParams(BaseModel):
    path: str = Field(..., description="文件路径")
    old_content: str = Field(..., description="要替换的原始内容")
    new_content: str = Field(..., description="替换后的内容")

# 自动生成 OpenAI Tool Definition：
{
    "type": "function",
    "function": {
        "name": "edit_file",
        "description": "在文件中查找并替换指定内容",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "文件路径"},
                "old_content": {"type": "string", "description": "要替换的原始内容"},
                "new_content": {"type": "string", "description": "替换后的内容"}
            },
            "required": ["path", "old_content", "new_content"]
        }
    }
}

# LLM 返回 tool_call → 反序列化为 Pydantic Model → 执行
tool_call.function.arguments = '{"path": "utils.py", "old_content": "...", "new_content": "..."}'
params = EditFileParams.model_validate_json(tool_call.function.arguments)
result = await edit_file_tool.execute(**params.model_dump())
```

---

### 3.6 LLMClient — LLM 接口封装

**职责**: 封装 OpenAI 兼容 API 调用，处理流式响应，统一错误处理。

**文件**: `codecli/llm/client.py`

#### 3.6.1 类接口

```python
class LLMClient:
    """LLM API 客户端封装"""

    def __init__(self, config: ModelConfig) -> None:
        self._client = AsyncOpenAI(
            api_key=config.api_key,
            base_url=config.base_url,
        )
        self._model = config.name
        self._max_tokens = config.max_tokens
        self._temperature = config.temperature

    async def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        *,
        stream: bool = True,
    ) -> AsyncIterator[StreamChunk]:
        """发起 Chat Completion 请求（流式）。

        Yields:
            StreamChunk: 包含 delta 内容、tool_calls 增量、usage 信息。
        """

    async def chat_no_stream(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
    ) -> AssistantMessage:
        """发起 Chat Completion 请求（非流式，用于压缩等内部调用）"""
```

#### 3.6.2 流式响应处理

```
LLM API Stream
    │
    ├── chunk: {delta: {content: "我"}}
    ├── chunk: {delta: {content: "来"}}
    ├── chunk: {delta: {content: "帮"}}
    ├── chunk: {delta: {content: "你"}}
    │       │
    │       └──→ StreamingDisplay 实时渲染到终端
    │
    ├── chunk: {delta: {tool_calls: [{index: 0, function: {name: "read"}}]}}
    ├── chunk: {delta: {tool_calls: [{index: 0, function: {arguments: '{"pa'}}]}}
    ├── chunk: {delta: {tool_calls: [{index: 0, function: {arguments: 'th":'}}]}}
    │       │
    │       └──→ StreamCollector 累积 tool_call 参数
    │
    └── chunk: {usage: {input_tokens: 1234, output_tokens: 567}}
            │
            └──→ CostTracker 记录消耗

最终组装为完整的 AssistantMessage:
{
    "role": "assistant",
    "content": "我来帮你...",        # 或 null（如果是纯工具调用）
    "tool_calls": [{...}],          # 完整的工具调用列表
}
```

---

### 3.7 MCPManager — MCP 客户端管理器

**职责**: 管理 MCP Server 的生命周期、工具发现和调用，适配为标准 Tool 接口。

**文件**: `codecli/mcp/manager.py`

#### 3.7.1 MCP Server 生命周期

```
MCPManager 初始化
    │
    ├── 读取 MCP 配置
    │     ├── ~/.codecli/mcp.json (全局)
    │     └── .codecli/mcp.json (项目级)
    │
    ├── 为每个 Server 创建 MCPServerHandle
    │     └── 状态: NOT_STARTED
    │
    └── 等待首次工具调用（懒启动）

首次调用 MCP 工具时:
    │
    ├── MCPServerHandle.start()
    │     ├── stdio: subprocess.Popen(command, stdin=PIPE, stdout=PIPE)
    │     ├── SSE: httpx.AsyncClient 连接 SSE endpoint
    │     └── HTTP: httpx.AsyncClient 连接 HTTP endpoint
    │
    ├── 发送 initialize 请求
    │
    ├── 发送 tools/list 请求 → 获取工具列表
    │
    ├── 为每个工具创建 MCPToolAdapter
    │     └── 注册到 ToolRegistry
    │
    └── 状态: RUNNING

Server 崩溃时:
    │
    ├── 检测到进程退出 / 连接断开
    ├── 状态: CRASHED
    ├── 自动重启 (最多 3 次)
    └── 重新注册工具

应用退出时:
    │
    ├── MCPManager.shutdown()
    ├── 向每个 Server 发送 shutdown 通知
    └── 终止所有子进程
```

#### 3.7.2 传输层抽象

```python
class MCPTransport(abc.ABC):
    """MCP 传输层抽象基类"""

    @abc.abstractmethod
    async def connect(self) -> None: ...

    @abc.abstractmethod
    async def send(self, message: dict[str, Any]) -> None: ...

    @abc.abstractmethod
    async def receive(self) -> dict[str, Any]: ...

    @abc.abstractmethod
    async def close(self) -> None: ...


class StdioTransport(MCPTransport):
    """stdio 传输 — 本地子进程通信"""

class SSETransport(MCPTransport):
    """SSE 传输 — HTTP Server-Sent Events"""

class StreamableHTTPTransport(MCPTransport):
    """Streamable HTTP 传输 — MCP 最新协议"""
```

---

### 3.8 MemoryManager — 记忆管理器

**职责**: 统一管理热记忆（文件）和冷记忆（向量库），提供记忆检索和写入的统一接口。

**文件**: `codecli/memory/memory_manager.py`

#### 3.8.1 记忆层架构

```
MemoryManager (统一接口)
    │
    ├── ProjectMemory (热记忆 — 文件系统)
    │     ├── CODECLIMEMORY.md (项目级)
    │     └── ~/.codeclimemory.md (全局级)
    │     │
    │     ├── read() → str           # 启动时读取全部内容
    │     ├── write(key, content)    # 追加/更新特定条目
    │     └── 特点: 每次 LLM 调用都注入 System Prompt
    │
    └── VectorStore (冷记忆 — Qdrant)
          ├── Qdrant (内嵌模式, 本地文件)
          │
          ├── store(content, metadata) → id
          ├── search(query, top_k) → list[Memory]
          └── 特点: 按需语义检索，不注入每次调用

EmbeddingProvider (抽象)
    ├── OpenAIEmbedding  → text-embedding-3-small (1536d)
    └── LocalEmbedding   → sentence-transformers (384d)
```

#### 3.8.2 记忆读写时序

**启动时 — 热记忆自动加载**:
```
Application.run()
    │
    ├── ProjectMemory.read("CODECLIMEMORY.md")
    │     └── 返回文件内容 → 注入 System Prompt
    │
    └── ProjectMemory.read("~/.codeclimemory.md")
          └── 返回文件内容 → 注入 System Prompt
```

**对话中 — 冷记忆按需检索**:
```
用户发送消息 "修复 retry 函数的超时 bug"
    │
    ├── MemoryManager.search_relevant(user_message)
    │     ├── EmbeddingProvider.embed(user_message) → vector
    │     ├── VectorStore.search(vector, top_k=3)
    │     └── 返回相关历史记忆:
    │           - "2026-05-30: retry 函数增加了 jitter 参数"
    │           - "2026-05-28: 修复过 timeout 参数未传递的问题"
    │
    └── 注入为 context message（紧跟 system 消息之后）
```

**会话结束 — 自动提取知识**:
```
会话结束 (用户退出 / Ctrl+D)
    │
    ├── MemoryManager.extract_and_store(session_messages)
    │     ├── 调用 LLM 提取关键知识点
    │     ├── EmbeddingProvider.embed(knowledge) → vector
    │     └── VectorStore.store(vector, payload={content, project, timestamp})
    │
    └── SessionStore.save(session)
```

---

## 4. 关键数据结构

### 4.1 核心消息格式

所有内部消息严格遵循 OpenAI Chat Completions API 格式：

```python
# System Message
{"role": "system", "content": "<系统指令>"}

# User Message
{"role": "user", "content": "<用户输入>"}

# Assistant Message (纯文本响应)
{"role": "assistant", "content": "<Agent 回复>"}

# Assistant Message (工具调用)
{
    "role": "assistant",
    "content": null,
    "tool_calls": [
        {
            "id": "call_abc123",
            "type": "function",
            "function": {
                "name": "edit_file",
                "arguments": "{\"path\": \"...\", \"old_content\": \"...\", \"new_content\": \"...\"}"
            }
        }
    ]
}

# Tool Result Message
{
    "role": "tool",
    "tool_call_id": "call_abc123",
    "content": "File edited successfully. 3 lines changed."
}
```

### 4.2 配置数据模型

```python
class AppConfig(BaseModel):
    """应用顶层配置"""
    model: ModelConfig
    agent: AgentConfig
    security: SecurityConfig
    ui: UIConfig
    memory: MemoryConfig
    mcp: MCPConfig

class ModelConfig(BaseModel):
    provider: str = "openai"
    name: str = "gpt-4o"
    api_key: str                          # 支持 ${ENV_VAR} 引用
    base_url: str = "https://api.openai.com/v1"
    max_tokens: int = 8000
    temperature: float = 0.0
    context_window: int = 128000          # 模型上下文窗口大小

class AgentConfig(BaseModel):
    max_retries: int = 3
    token_budget: int = 200000
    auto_compact_threshold: float = 0.7   # context_window 的比例
    loop_detection_threshold: int = 5

class SecurityConfig(BaseModel):
    allowed_paths: list[str] = ["./"]
    blocked_paths: list[str] = ["~/.ssh", "~/.aws", "~/.gnupg"]
    command_whitelist: list[str] = ["git", "ls", "cat", "grep", "find", "echo", "pwd", "which"]
    auto_approve_reads: bool = True
    hitl_timeout_seconds: int = 300

class MemoryConfig(BaseModel):
    project_memory_file: str = "CODECLIMEMORY.md"
    global_memory_file: str = "~/.codeclimemory.md"
    vector_db_path: str = "~/.codecli/memory/qdrant_data"
    auto_extract_memories: bool = True
    embedding: EmbeddingConfig = EmbeddingConfig()

class EmbeddingConfig(BaseModel):
    provider: str = "openai"              # "openai" | "local"
    model: str = "text-embedding-3-small"
    dimensions: int = 1536
```

### 4.3 会话存储格式

```python
class SessionData(BaseModel):
    """会话持久化数据结构"""
    session_id: str                       # UUID
    created_at: str                       # ISO8601
    updated_at: str                       # ISO8601
    model: str                            # 使用的模型名
    working_directory: str                # 工作目录
    messages: list[dict[str, Any]]        # 完整消息历史
    total_input_tokens: int
    total_output_tokens: int
    total_cost_usd: float
    summary: str                          # 自动生成的会话摘要
    permission_grants: list[dict]         # 会话级授权记录
```

---

## 5. 跨切面关注点

### 5.1 错误处理策略

```
错误类型                    处理方式                          用户感知
─────────────────────────────────────────────────────────────────────
工具执行错误                 错误信息注入上下文 → LLM 自修复      Spinner 显示 "正在修复..."
  (FileNotFound,                                              
  SyntaxError 等)                                              

LLM API 错误               指数退避重试 (最多 3 次)             "API 连接中，正在重试..."
  (RateLimit,              
  Timeout 等)              

权限拒绝                    返回拒绝消息给 LLM                  无（LLM 自行调整策略）
  (HITL denied)            

Token 预算超限              熔断，保存会话，交还控制权           "Token 预算已耗尽，会话已保存"

MCP Server 崩溃            自动重启 (最多 3 次)                 "MCP Server 重启中..."

未预期异常                  捕获，记录日志，保存会话             "发生内部错误，会话已保存"
  (任何未捕获异常)          
```

### 5.2 日志架构

```
日志输出分为两个独立通道：

1. 终端输出通道 (Rich Console)
   → 面向用户的格式化信息
   → Markdown 渲染、Diff 视图、Spinner 等
   → 不经过 logging 模块

2. 文件日志通道 (logging → ~/.codecli/logs/codecli.log)
   → 面向调试的结构化日志
   → 包含时间戳、模块名、日志级别
   → 记录所有 LLM 调用、工具执行、错误信息
   → 日志轮转: 单文件最大 10MB, 保留 5 个历史文件
```

### 5.3 信号处理

```python
# Ctrl+C (SIGINT): 中断当前操作
#   - 如果在等待 LLM 响应 → 取消请求，保留已有上下文
#   - 如果在执行工具 → 终止工具执行，返回中断信息给 LLM
#   - 如果在等待用户输入 → 忽略（由 input handler 处理）

# Ctrl+D (EOF): 退出会话
#   - 触发会话保存
#   - 触发知识提取（如果配置开启）
#   - 优雅关闭 MCP Servers
#   - 显示会话统计（Token/费用）

# SIGTERM: 优雅关闭
#   - 同 Ctrl+D
```

---

## 6. 文件系统布局

### 6.1 全局数据目录

```
~/.codecli/                                  # XDG_DATA_HOME/codecli (Linux/macOS)
│                                            # %APPDATA%\codecli (Windows)
│
├── config.json                              # 全局配置
├── mcp.json                                 # 全局 MCP 配置
│
├── sessions/                                # 会话存储
│   ├── a1b2c3d4-...-session.json           # 单个会话数据
│   ├── e5f6g7h8-...-session.json
│   └── ...
│
├── memory/                                  # 长期记忆
│   └── qdrant_data/                         # Qdrant 向量数据文件
│       ├── collection/                      # Qdrant 内部结构
│       └── ...
│
├── logs/                                    # 运行日志
│   ├── codecli.log                          # 当前日志
│   ├── codecli.log.1                        # 轮转备份
│   └── ...
│
├── cost_history.json                        # 历史费用统计
│
└── backups/                                 # 文件编辑备份
    └── <timestamp>/                         # 每次编辑一个时间戳目录
        ├── <original_file_hash>.bak         # 原始文件备份
        └── manifest.json                    # 备份清单 (路径映射)
```

### 6.2 项目级数据

```
<project_root>/
├── .codecli/                                # 项目级配置目录
│   ├── config.json                          # 项目级配置覆盖
│   └── mcp.json                             # 项目级 MCP 配置
│
├── .codeclirules                            # 项目级 System Prompt 自定义
│
├── CODECLIMEMORY.md                         # 项目级热记忆文件
│
└── ...                                      # 项目源代码
```

---

## 7. 扩展点

### 7.1 添加新的内置工具

```python
# 1. 定义参数 Schema
class MyToolParams(BaseModel):
    arg1: str = Field(..., description="参数1说明")
    arg2: int = Field(default=10, description="参数2说明")

# 2. 实现工具类
class MyTool(BaseTool):
    @property
    def name(self) -> str:
        return "my_tool"

    @property
    def description(self) -> str:
        return "这个工具的功能描述，LLM 会阅读这段话来决定是否使用此工具"

    @property
    def parameters_schema(self) -> type[BaseModel]:
        return MyToolParams

    async def execute(self, arg1: str, arg2: int = 10) -> str:
        # 实现工具逻辑
        return "执行结果"

# 3. 在 Application._register_builtin_tools() 中注册
self.tool_registry.register(MyTool())
```

### 7.2 添加新的 MCP 传输方式

```python
# 1. 实现 MCPTransport 抽象基类
class NewTransport(MCPTransport):
    async def connect(self) -> None: ...
    async def send(self, message: dict) -> None: ...
    async def receive(self) -> dict: ...
    async def close(self) -> None: ...

# 2. 在 MCPManager 的 transport 工厂中注册
TRANSPORT_FACTORY = {
    "stdio": StdioTransport,
    "sse": SSETransport,
    "http": StreamableHTTPTransport,
    "new_transport": NewTransport,        # 新增
}
```

### 7.3 添加新的 Embedding Provider

```python
# 1. 实现 EmbeddingProvider 接口
class NewEmbeddingProvider(EmbeddingProvider):
    async def embed(self, text: str) -> list[float]: ...
    async def embed_batch(self, texts: list[str]) -> list[list[float]]: ...

    @property
    def dimensions(self) -> int: ...

# 2. 在 EmbeddingProvider 工厂中注册
EMBEDDING_PROVIDERS = {
    "openai": OpenAIEmbedding,
    "local": LocalEmbedding,
    "new_provider": NewEmbeddingProvider,  # 新增
}
```

---

## 8. 性能与资源约束

### 8.1 内存占用估算

| 组件 | 估算内存 | 说明 |
|------|----------|------|
| Python 解释器 | ~30 MB | 基础运行时 |
| 依赖库加载 | ~50 MB | openai, rich, pydantic, httpx 等 |
| messages 列表 | 0.5-5 MB | 取决于对话长度，压缩后控制在合理范围 |
| Qdrant 内嵌引擎 | ~50 MB | 包含索引和缓存 |
| MCP Server 进程 | 各异 | 每个 stdio Server 独立进程 |
| **总计** | **~130-150 MB** | 不含 MCP Server |

### 8.2 关键路径延迟

```
用户输入 → 首 Token 输出:

  输入处理           < 1ms
  上下文压缩         < 10ms   (microcompact)
  System Prompt 组装 < 5ms
  消息序列化         < 5ms
  ───────────────────────────
  框架层总延迟       < 20ms

  网络传输 + LLM 推理  500ms - 5s   (取决于 Provider)
  流式首 Token        100ms - 2s    (取决于 Provider)
  ───────────────────────────
  用户感知延迟       ≈ LLM 首 Token 延迟 + 20ms
```

### 8.3 并发模型

```
主事件循环 (asyncio)
    │
    ├── 协程: Agent Loop (主任务)
    │     ├── await LLM API 调用
    │     ├── await 工具执行
    │     └── await HITL 审批等待
    │
    ├── 协程: MCP Server 监控
    │     └── 监听 Server 进程状态
    │
    ├── 协程: 会话自动保存 (定时器)
    │     └── 每轮对话后触发
    │
    └── 线程池 (asyncio.to_thread)
          ├── tiktoken Token 计数 (CPU 密集)
          ├── AST 解析 (CPU 密集)
          └── 文件系统大量遍历 (避免阻塞)
```

---

## 9. 安全架构

### 9.1 安全边界

```
┌─────────────────────────────────────────────────────────────┐
│                    信任边界 (Trust Boundary)                 │
│                                                             │
│  ┌─────────────┐         ┌──────────────┐                  │
│  │  用户输入    │ ──────→ │  Agent Loop  │                  │
│  │  (可信)      │         │  (受控)       │                  │
│  └─────────────┘         └──────┬───────┘                  │
│                                 │                           │
│                    ┌────────────┼────────────┐              │
│                    │            │            │              │
│                    ▼            ▼            ▼              │
│              ┌──────────┐ ┌────────┐ ┌──────────┐          │
│              │ LLM 输出 │ │ 工具   │ │ MCP      │          │
│              │ (不可信) │ │ 调用   │ │ Server   │          │
│              └──────────┘ └────┬───┘ └────┬─────┘          │
│                                │          │                 │
├────────────────────────────────┼──────────┼─────────────────┤
│            Permission Manager  │          │   安全拦截层     │
│            (权限检查 + HITL)   │          │                 │
├────────────────────────────────┼──────────┼─────────────────┤
│                                ▼          ▼                 │
│                          ┌──────────────────┐              │
│                          │   操作系统资源     │              │
│                          │  文件·进程·网络    │              │
│                          └──────────────────┘              │
└─────────────────────────────────────────────────────────────┘
```

### 9.2 安全不变量

1. **LLM 输出永远不可信**: 所有来自 LLM 的工具调用必须经过 PermissionManager 检查
2. **路径始终规范化**: 所有文件路径在检查前先做 `Path.resolve()` 规范化，防止 `../` 逃逸
3. **命令注入防御**: Shell 命令不通过字符串拼接执行，使用参数列表传递
4. **敏感路径硬编码黑名单**: `~/.ssh`、`~/.aws`、`~/.gnupg` 等路径即使用户配置为允许，框架仍硬性拒绝
5. **备份先行**: 任何文件修改操作前，先创建备份副本

---

## 10. 未来扩展架构预留 (v2.0+)

### 10.1 Multi-Agent 扩展点

当前 MVP 的 `AgentLoop` 设计已预留 Multi-Agent 扩展能力：

```
v1.0 (MVP):
  Application → AgentLoop (单实例)

v2.0 (Multi-Agent):
  Application → AgentOrchestrator
                    ├── MainAgentLoop (主 Agent)
                    ├── SubagentPool
                    │     ├── SubagentLoop (实例 1)
                    │     ├── SubagentLoop (实例 2)
                    │     └── ...
                    └── MessageBus
                          └── 内存队列 (asyncio.Queue)
```

**预留设计**:
- `AgentLoop` 的构造函数接受所有依赖注入 → Subagent 只需传入不同的参数即可创建新实例
- `ToolRegistry` 支持工具子集 → Subagent 可以只拥有部分工具权限
- `ContextManager` 独立实例 → 每个 Subagent 有独立的消息历史
- `PermissionManager` 支持继承 → Subagent 继承父 Agent 的已有授权

### 10.2 Skills 扩展点

```
v3.0 (Skills):
  ToolRegistry
      ├── Built-in Tools
      ├── MCP Tools
      └── Skill-loaded Tools  ← 新增
            └── SkillLoader
                  ├── 读取 SKILL.md 指令
                  ├── 注册 Skill 专属工具
                  └── 注入 Skill 专属 System Prompt 片段
```

### 10.3 沙箱扩展点

```
v3.0 (Sandbox):
  ShellTool.execute()
      ├── mode: "local" → 直接 subprocess 执行
      └── mode: "sandbox" → DockerExecutor
                              ├── 构建临时容器
                              ├── 挂载工作目录 (只读或读写)
                              ├── 执行命令
                              └── 收集输出 → 返回结果
```

---

## 4. 数据模型 (Data Models)

### 4.1 SessionData (会话持久化模型)

会话数据以 JSON 格式存储在 `~/.codecli/sessions/<session_id>.json`。

```json
{
  "session_id": "uuid-string",
  "created_at": "ISO-8601",
  "updated_at": "ISO-8601",
  "summary": "一句话概括当前会话进展",
  "total_tokens": 12500,
  "cost_usd": 0.05,
  "messages": [
    {"role": "user", "content": "..."},
    {"role": "assistant", "tool_calls": [...]},
    {"role": "tool", "tool_call_id": "...", "content": "..."}
  ],
  "permission_grants": [
    {"action": "read_file", "target": "/path/*", "scope": "SESSION"}
  ]
}
```

### 4.2 Qdrant Vector Payload (长期记忆模型)

向量库中的附加 Payload 数据结构：

```json
{
  "id": "uuid-string",
  "type": "error_fix | code_snippet | user_preference",
  "content": "具体的记忆文本内容",
  "project_path": "/absolute/path/to/project",
  "created_at": "ISO-8601",
  "tags": ["python", "asyncio", "bugfix"]
}
```

---

## 5. 项目目录结构

> 核心文件夹作用约定：

```
codecli/
├── .agents/               # Agent 专属目录
│   └── docs/              # 项目架构、需求规范及流程控制文档
│       └── task/          # 执行态的 task-*.md 任务文件
├── codecli/
│   ├── cli.py             # CLI 入口，解析参数，初始化 Application
│   ├── core/              # Layer 2 & 3: Agent Loop, Context, Permission
│   ├── llm/               # API 通信底层，Token 计算
│   ├── tools/             # Layer 4: 基础能力工具 (文件操作, Shell, 搜索)
│   ├── mcp/               # Layer 4: MCP 客户端与传输协议支持
│   ├── memory/            # 长期记忆与向量检索逻辑
│   ├── ui/                # Layer 1: 终端富文本渲染，输入处理
│   ├── config/            # Layer 5: 配置解析与合并
│   └── persistence/       # Layer 5: 会话保存，成本追踪
└── tests/                 # 测试代码，目录结构与源码一一对应
```

---

## 6. 内部 API 规范 (API Specification)

### 6.1 组件交互范式

- **请求与参数传递**: 核心组件间的复杂参数传递必须使用 `Pydantic BaseModel`，避免传递过长的参数列表或松散的字典。
- **返回格式统一**: 工具 (Tools) 的 `execute` 方法必须返回明确的数据结构或字符串。成功时直接返回结果，失败时抛出派生自 `CodeCLIError` 的异常。

### 6.2 异常返回格式

为了让 Agent Loop 能正确处理工具执行失败，所有底层抛出的 `CodeCLIError` 都会在 `AgentLoop._dispatch_tool` 中被捕获，并转化为标准的错误响应返回给 LLM（避免应用崩溃）：

```python
# 工具执行失败时返回给 LLM 的格式
{
    "role": "tool",
    "tool_call_id": "...",
    "content": "Error: [ExceptionClassName] Detailed error message. Please fix the arguments and try again."
}
```

### 6.3 异步接口规范
所有涉及 I/O 的方法（如 `LLMClient.chat`, `BaseTool.execute`, `MCPClient.call_tool`）必须声明为 `async def`。调用方必须通过 `await` 获取结果，不得使用 `asyncio.run()` 阻塞当前事件循环。
