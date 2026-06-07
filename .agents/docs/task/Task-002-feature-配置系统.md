---
状态: done
角色: 审阅 Agent
---

# CodeCLI 任务文件：Task-002-feature-配置系统

## §1 任务目标
实现 `AppConfig` 及其所有子配置类的 Pydantic 数据模型定义；实现 `ConfigLoader`，支持多层级配置合并（默认值 → 全局 JSON → 项目 JSON → 环境变量 → CLI 参数），并支持在配置文件中通过 `${ENV_VAR:default}` 语法引用环境变量。

## §2 约束边界
- **第三方依赖**：仅允许使用 `pydantic` 和 Python 标准库。严禁引入 `pydantic-settings`、`click`、`typer` 等不在 `tech.md` 白名单内的第三方库。
- **配置文件格式**：配置文件以 JSON 格式存储（`config.json`），暂不需要支持 YAML。
- **CLI 参数解析**：基于 Python 标准库 `argparse` 手动解析配置覆盖。
- **环境变量作用域**：从环境中提取的环境变量覆盖配置时，只处理以 `CODECLI_` 作为前缀的变量，或明确指定的 CLI 参数。对于配置文件中字符串值里的 `${ENV_VAR:default}` 替换，则可以引用任意环境变量。

## §3 验收标准
1. **Schema 校验**：所有配置项的数据类型正确验证，配置类实例化时包含完整的默认值。
2. **多层合并优先级**：对于同一个配置项（如模型名称），在多处定义时，优先级严格按照 `CLI > 环境变量 > 项目JSON > 全局JSON > 默认值` 的顺序覆盖。
3. **环境变量替换**：
   - 配置 JSON 文件中可以使用 `${API_KEY}` 或 `${API_KEY:default_value}`，`ConfigLoader` 需能正确将其替换为真实的环境变量值或默认值。
   - 引用了不存在的变量且未提供默认值时，应抛出明确的异常。
4. **CLI 覆盖测试**：手动运行 `codecli --model deepseek-chat`，能够正确覆盖默认的 `gpt-4o` 模型名。

## §4 设计方案

### 4.1 配置文件与层级定义
配置加载顺序（后加载的覆盖先加载的）：
1. 默认值（Pydantic `Field(default=...)` 中定义）
2. 全局 JSON：`~/.codecli/config.json` (或系统对应的 User Data 目录)
3. 项目 JSON：`./.codecli/config.json` (当前工作目录下的 `.codecli` 文件夹)
4. 环境变量：以 `CODECLI_` 为前缀，如 `CODECLI_MODEL_NAME=gpt-4o` 映射到 `{"model": {"name": "gpt-4o"}}`
5. CLI 参数：通过 `argparse` 解析传入。

### 4.2 配置 Schema 定义 (`codecli/config/models.py`)
定义符合 Pydantic v2 标准的模型类（详见 `architecture.md` §4.2）：
- `ModelConfig`, `AgentConfig`, `SecurityConfig`, `MemoryConfig`, `EmbeddingConfig`, `MCPConfig`, `UIConfig`
- `AppConfig`: 顶层容器，包含以上所有子模型。

### 4.3 ConfigLoader 实现 (`codecli/config/loader.py`)

#### 核心类签名
```python
import argparse
from pathlib import Path
from typing import Any, Dict, List, Optional
from codecli.config.models import AppConfig

class ConfigLoader:
    def __init__(self, global_config_path: Path, project_config_path: Path):
        self.global_config_path = global_config_path
        self.project_config_path = project_config_path

    def load(self, argv: Optional[List[str]] = None) -> AppConfig:
        """执行加载流程并返回校验后的配置模型。"""
```

#### 内部辅助方法
- `_load_json_as_dict(path: Path) -> dict[str, Any]`：安全读取 JSON 文件，不存在则返回空字典。
- `_parse_env_vars() -> dict[str, Any]`：遍历 `os.environ`，提取 `CODECLI_` 变量并转换为嵌套字典。
- `_parse_cli_args(argv: List[str]) -> dict[str, Any]`：使用 `argparse` 解析 `--model`, `--max-tokens` 等 CLI 参数并转换为嵌套字典。
- `_deep_merge(base: dict[str, Any], update: dict[str, Any]) -> dict[str, Any]`：递归地将 `update` 字典合并到 `base` 字典。
- `_resolve_env_references(config_dict: dict[str, Any]) -> dict[str, Any]`：递归遍历字典，使用正则表达式查找字符串中的 `${VAR}` 和 `${VAR:default}`，并用 `os.environ` 进行替换。若未找到且无默认值，抛出 `CodeCLIError` 子类异常。

### 4.4 初始化入口 (`codecli/cli.py`)
在 `main()` 函数中初始化 `ConfigLoader`：
```python
global_path = Path.home() / ".codecli" / "config.json"
project_path = Path.cwd() / ".codecli" / "config.json"
loader = ConfigLoader(global_path, project_path)
app_config = loader.load(sys.argv[1:])
# 传递给 Application(app_config)
```

### 4.7 开发交接说明
- **开发 Agent 注意**：`pydantic` 配置中字段名可能带有下划线，在使用字典深层合并时，请确保层级关系正确（如 `model.name` 映射到 `{"model": {"name": ...}}`）。
- `${ENV_VAR:default}` 正则表达式建议使用 `\$\{([A-Za-z0-9_]+)(?::([^}]*))?\}`，并处理转义或复杂边界。注意只需要对 String 类型的值进行递归查找和替换。

## §5 测试策略
请开发 Agent 使用 TDD（测试驱动开发）模式，确保编写以下测试：
1. **Given** 多个空 JSON 和空环境，**When** 调用 `load()`，**Then** 返回包含默认值的 `AppConfig`。
2. **Given** 全局 JSON、项目 JSON、环境变量和 CLI 参数都有提供，**When** 调用合并逻辑，**Then** 最终字典的值匹配 CLI 参数（最高优先级）。
3. **Given** 一个包含 `${MY_API_KEY}` 的 JSON 字符串，**When** 调用解析，**Then** 正确替换为系统环境变量的值。
4. **Given** 包含 `${UNKNOWN_VAR:fallback}` 的配置，**When** 解析，**Then** 替换为 `fallback`。
5. **Given** 包含 `${MISSING_VAR}` 且未提供环境变量，**When** 解析，**Then** 抛出 `ConfigurationError` 异常。

## §6 实现记录

**改动文件表与锚点**:
- `codecli/exceptions.py` (修改): 增加 `CodeCLIError`, `ConfigurationError`
- `codecli/config/models.py` (修改): 完整实现 `AppConfig` 及各个子模块配置类的 Pydantic Schema
- `codecli/config/loader.py` (修改): 实现 `ConfigLoader` 进行配置的多层合并和环境变量解析，包含对 `--model` 的特殊适配
- `codecli/cli.py` (修改): 在 `main()` 中集成 `ConfigLoader` 并透传 CLI 参数，同时增加模型名称打印以供测试
- `tests/config/test_loader.py` (新增): 根据给定的五大场景编写并执行 TDD 测试代码

**设计偏差说明**:
为适应通过 `codecli --model deepseek-chat` 进行配置覆盖，专门在 `_parse_cli_args` 方法中添加了对 `--model` 的识别逻辑以直接覆盖 `model.name`，无其他偏差。

**测试覆盖范围**:
根据设计要求的五大 Given-When-Then 场景完全覆盖，测试文件 `test_loader.py` 全部执行通过。同时 CLI 终端调用验证通过。

**物理凭证 (终端日志)**:
```text
============================= test session starts =============================
platform win32 -- Python 3.14.5, pytest-9.0.3, pluggy-1.6.0
rootdir: D:\zuomian\future\orzcor-obsidian\10_Project\CodeCLi
configfile: pyproject.toml
plugins: anyio-4.13.0, asyncio-1.4.0, cov-7.1.0, mock-3.15.1
asyncio: mode=Mode.STRICT, debug=False, asyncio_default_fixture_loop_scope=None, asyncio_default_test_loop_scope=function
collected 5 items

tests\config\test_loader.py .....                                        [100%]

============================== 5 passed in 1.60s ==============================

> uv run python -m codecli --model deepseek-chat
CodeCLI MVP v1.0 Initialized
Model: deepseek-chat
```

**【返工记录】**:
针对审阅反馈，已在 `codecli/config/loader.py` 和 `codecli/config/models.py` 中补充完整的 Google Style Docstring，涵盖了模块、类以及内部辅助函数的所有 `Args`, `Returns`, `Raises` 说明。

## §7 审阅记录

- **审阅结果**: 通过 (复审完成)
- **审阅时间**: 2026-06-05
- **缺陷报告**: (已在复审中确认修复)
  1. **代码质量问题（开发问题）**：违反了 `tech.md` §6.1 关于文档字符串（Docstring）的强制规范。
     - `codecli/config/loader.py` 中的 `ConfigLoader` 类及 `load` 函数未采用 Google Style 编写 docstring，缺失了 `Args`, `Returns`, `Raises` 等详细标注。其内部方法（如 `_deep_merge`、`_parse_env_vars` 等）也完全缺失了 docstring。
     - `codecli/config/models.py` 中丢失了模块级别的 docstring，且各个子配置类（如 `ModelConfig`, `AgentConfig` 等）未编写类说明。
  
- **复审结论**：
  开发 Agent 已为 `models.py` 和 `loader.py` 补齐了模块、类和方法级别的 Google Style Docstring，参数、返回值和异常说明清晰完整，符合 `tech.md` 规范。所有验收标准均已满足，测试通过，同意结束当前任务。

（审阅 Agent 已签署通过）

