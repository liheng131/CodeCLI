---
状态: done
角色: 审阅 Agent
---

# CodeCLI 任务文件：Task-003-feature-异常体系与日志系统

## §1 任务目标
1. 建立系统统一的自定义异常体系，确保所有特定错误均继承自公共基类。
2. 配置应用级别的日志系统，将结构化调试信息轮转存储到本地文件。
3. 搭建 `Application` 类的构造函数骨架，用 Mock 对象跑通 5 层架构的依赖注入与组装流程。

## §2 约束边界
- **日志库**：强制使用 Python 标准库 `logging`，不可使用 loguru 等第三方库。
- **日志输出**：为了不破坏后续引入的 Rich 终端 UI，默认状态下所有日志仅输出到日志文件（`~/.codecli/logs/codecli.log`）。仅在传入 `--debug` 标志时，才将日志同步输出到标准错误 (`stderr`)。
- **Mock 占位**：在 `Application` 构造中，除了 `AppConfig` 外，其他组件尚未实现，必须使用 Mock / Dummy 对象占位，避免阻塞主流程验证。

## §3 验收标准
1. **异常体系**：所有列出的自定义异常可用且统一继承自 `CodeCLIError`。
2. **日志写入**：执行 `codecli` 后，`~/.codecli/logs/codecli.log` 文件被正确创建，并且包含 `Application` 启动相关的调试日志。日志大小限制为单文件最大 10MB，保留 5 个历史备份。
3. **架构组装**：启动时 `Application` 类能够正常实例化，将各层组件按架构图顺序挂载在自身。

## §4 设计方案

### 4.1 异常体系设计 (`codecli/exceptions.py`)
定义系统的基础异常树，所有异常最终继承自内置的 `Exception`：
- `CodeCLIError`: 所有 CodeCLI 自定义异常的基类
- `ToolExecutionError`: 工具执行失败（内部可包含工具名和详细错误栈）
- `PermissionDeniedError`: 用户或策略拒绝了某项敏感操作权限
- `TokenBudgetExceededError`: 会话/任务消耗的 Token 数超过配置上限
- `MCPConnectionError`: 与外部 MCP Server 通信断开或握手失败
- `CompactionError`: 上下文压缩流程发生异常
- `ConfigurationError`: 配置解析、校验失败或环境变量缺失（Task 2 已引入，在此统一梳理）

### 4.2 日志系统初始化 (`codecli/logger.py`)
提供 `setup_logging(debug: bool = False)` 函数。
- **编程式配置**：通过代码手动向 Root Logger (`logging.getLogger()`) 注册 Handler，保持最轻量化。
- **目录保证**：在初始化日志前，使用 `Path.home() / ".codecli" / "logs"` 自动 `mkdir(parents=True, exist_ok=True)` 创建日志目录。
- **RotatingFileHandler**：使用 `logging.handlers.RotatingFileHandler` 写入 `codecli.log`。设置 `maxBytes=10*1024*1024`，`backupCount=5`。
- **StreamHandler**：如果 `debug=True`，则向 Root Logger 增加一个写入 `sys.stderr` 的 `StreamHandler`。
- **Formatter**：所有日志的格式固定为 `%(asctime)s - %(name)s - %(levelname)s - %(message)s`。

### 4.3 应用核心骨架 (`codecli/app.py`)
创建 `Application` 类作为系统的组合根 (Composition Root)：
```python
from unittest.mock import MagicMock
from codecli.config.models import AppConfig
import logging

logger = logging.getLogger(__name__)

class Application:
    def __init__(self, config: AppConfig):
        self.config = config
        
        # Layer 5: 持久化层
        self.session_store = MagicMock()
        self.cost_tracker = MagicMock()
        self.vector_store = MagicMock()

        # Layer 4: 能力供应层
        self.embedding_provider = MagicMock()
        self.tool_registry = MagicMock()
        self.mcp_manager = MagicMock()

        # Layer 3: 上下文管理层
        self.token_counter = MagicMock()
        self.memory_manager = MagicMock()
        self.compaction = MagicMock()
        self.context_manager = MagicMock()
        self.prompt_builder = MagicMock()

        # Layer 2: 中枢控制层
        self.llm_client = MagicMock()
        self.permission_manager = MagicMock()
        self.agent_loop = MagicMock()

        # Layer 1: 交互层
        self.console = MagicMock()
        self.renderer = MagicMock()
        self.streaming_display = MagicMock()
        self.input_handler = MagicMock()

        logger.info("Application initialized with dummy components")

    async def run(self):
        logger.info("Application run loop started")
        # 暂时为空或仅打印日志，后续任务补充
```

### 4.4 CLI 入口适配 (`codecli/cli.py`)
修改 T02 中完成的 CLI 入口：
1. 增加 `--debug` 参数解析（`argparse` 中添加布尔类型 flag）。
2. 在 `ConfigLoader` 前尽早调用 `setup_logging(debug_mode)` 初始化日志。
3. 实例化并调用 `await Application(config).run()`（使用 `asyncio.run()` 启动）。

### 4.7 开发交接说明
- 测试时注意：因为全局日志影响环境，使用 `pytest` 测试 `setup_logging` 时，可通过 `logging.getLogger().handlers.clear()` 或 mocker 来避免 Handler 相互干扰。
- 如果 T02 中已经新建了 `codecli/exceptions.py`，请将其合并且补充上述其他异常类。
- 请记得将 `--debug` 参数在 argparse 解析后剔除，以免影响后续 `ConfigLoader` 误解析。

## §5 测试策略
开发 Agent 需使用 TDD 循环覆盖以下核心场景：
1. **Given** 调用 `setup_logging(debug=False)`，**When** 检查 Root Logger 的 handlers，**Then** 只存在 `RotatingFileHandler`。
2. **Given** 调用 `setup_logging(debug=True)`，**When** 检查 Root Logger 的 handlers，**Then** 同时存在 `RotatingFileHandler` 和 `StreamHandler`。
3. **Given** 一段触发了 `ToolExecutionError` 的抛出逻辑，**When** 使用 `except CodeCLIError` 捕获，**Then** 异常成功被基类捕获。
4. **Given** `Application` 实例化，**When** 传入有效的 `AppConfig`，**Then** 对象内部成功挂载各大 Layer 的属性且运行不崩溃。

## §6 实现记录

**改动文件表与锚点**:
- `codecli/exceptions.py` (修改): 补全了 `ToolExecutionError`, `PermissionDeniedError`, `TokenBudgetExceededError`, `MCPConnectionError`, `CompactionError` 等异常定义，均继承自 `CodeCLIError`。
- `codecli/logger.py` (新增): 实现 `setup_logging` 函数，配置了文件轮转日志，并在 `--debug` 下输出到 `stderr`。
- `codecli/app.py` (新增): 定义 `Application` 组合根骨架，使用 `MagicMock` 占位注入各层。
- `codecli/cli.py` (修改): `argparse` 中拦截 `--debug`，提早调用 `setup_logging`，并执行 `asyncio.run(app.run())`。
- `tests/core/test_exceptions.py`, `tests/core/test_logger.py`, `tests/core/test_app.py` (新增): 100% 覆盖验收标准的四项要求。

**设计偏差说明**:
测试 `setup_logging` 时，因为 Pytest 会默认注入 `LogCaptureHandler`，干扰 `RootLogger` 的 Handlers 数量断言，所以在测试代码中增加了对 `LogCaptureHandler` 的显式过滤。

**物理凭证 (终端日志)**:
```text
============================= test session starts =============================
platform win32 -- Python 3.14.5, pytest-9.0.3, pluggy-1.6.0
rootdir: D:\zuomian\future\orzcor-obsidian\10_Project\CodeCLi
configfile: pyproject.toml
plugins: anyio-4.13.0, asyncio-1.4.0, cov-7.1.0, mock-3.15.1
asyncio: mode=Mode.STRICT, debug=False, asyncio_default_fixture_loop_scope=None, asyncio_default_test_loop_scope=function
collected 5 items

tests\core\test_exceptions.py ..                                         [ 40%]
tests\core\test_app.py .                                                 [ 60%]
tests\core\test_logger.py ..                                             [100%]

============================== 5 passed in 0.24s ==============================

> uv run python -m codecli --debug
2026-06-05 01:04:47,401 - codecli.app - INFO - Application initialized with dummy components
2026-06-05 01:04:47,403 - asyncio - DEBUG - Using proactor: IocpProactor
2026-06-05 01:04:47,406 - codecli.app - INFO - Application run loop started
CodeCLI MVP v1.0 Initialized
Model: gpt-4o
```

**【返工记录 (2026-06-05)】**:
针对审阅反馈，已在 `tests/core/test_logger.py` 中引入 `tmp_path` 和 `monkeypatch`，并通过 `monkeypatch.setattr("pathlib.Path.home", lambda: tmp_path)` 将日志写入路径重定向到了隔离的临时目录，彻底清除了对真实宿主环境（`~/.codecli/logs`）的污染，满足了测试隔离红线的要求。

## §7 审阅记录

- **审阅结果**: 通过 (复审完成)
- **审阅时间**: 2026-06-05
- **缺陷报告**: (已在复审中确认修复)
  1. **测试规范违规（开发问题）**：严重违反了 `rule-testing.md` 中的「Mock 纪律红线」。
     - `tests/core/test_logger.py` 在测试 `setup_logging` 时，未对 `Path.home()` 或文件读写进行 Mock。这导致每次运行单元测试时，都会在宿主机的真实用户目录 `~/.codecli/logs/` 下创建和写入真实的 `codecli.log` 文件，污染了本地环境。
  
- **复审结论**：
  开发 Agent 已经在 `test_logger.py` 中引入了 `tmp_path` 与 `monkeypatch`，并在执行测试逻辑前成功拦截了 `Path.home()` 返回临时隔离路径。环境污染问题已被消除，所有验收标准均已满足，测试通过，同意结束当前任务。

（审阅 Agent 已签署通过）
