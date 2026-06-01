# CodeCLI — 技术栈规范 (Tech Stack Specification)

> **版本**: v1.0 (MVP)
> **创建日期**: 2026-06-02
> **目标读者**: 编程 Agent / 开发者
> **配套文档**: [requirements.md](./requirements.md)

---

## 1. 语言与运行时

| 项目 | 规范 |
|------|------|
| **语言** | Python |
| **最低版本** | 3.11 |
| **推荐版本** | 3.12+ |
| **异步运行时** | asyncio（标准库，无第三方依赖） |
| **类型系统** | 全量 Type Hints，使用 `from __future__ import annotations` |

### 1.1 Python 版本特性要求

- **3.11+**: `ExceptionGroup`、`TaskGroup`、更快的 CPython、更好的错误提示
- **3.12+** (推荐): 性能进一步提升、`type` 语句、改进的 f-string 解析

### 1.2 异步编程规范

```python
# 所有 I/O 密集操作必须使用 async/await
# Agent Loop、LLM 调用、文件 I/O、网络请求、MCP 通信均为异步

import asyncio

async def main():
    """应用入口使用 asyncio.run() 启动"""
    ...

if __name__ == "__main__":
    asyncio.run(main())
```

**关键原则**:
- 所有对外 I/O（LLM API、文件系统、Shell 命令、MCP 通信）使用 `async/await`
- CPU 密集型任务（如 Token 计数、AST 解析）使用 `asyncio.to_thread()` 避免阻塞事件循环
- 并发任务使用 `asyncio.TaskGroup`（Python 3.11+）管理生命周期
- 禁止在异步上下文中使用同步阻塞调用（如 `time.sleep()`、同步 `requests`）

---

## 2. 项目构建与包管理

### 2.1 构建系统

| 项目 | 选型 |
|------|------|
| **构建后端** | hatchling |
| **项目元数据** | pyproject.toml (PEP 621) |
| **包管理器** | uv |
| **虚拟环境** | uv venv (自动管理) |

### 2.2 pyproject.toml 模板

```toml
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "codecli"
version = "0.1.0"
description = "智能 CLI 编程 Agent"
readme = "README.md"
license = "MIT"
requires-python = ">=3.11"
authors = [
    { name = "CodeCLI Team" },
]
keywords = ["cli", "agent", "llm", "coding-assistant"]
classifiers = [
    "Development Status :: 3 - Alpha",
    "Environment :: Console",
    "Intended Audience :: Developers",
    "Programming Language :: Python :: 3.11",
    "Programming Language :: Python :: 3.12",
    "Programming Language :: Python :: 3.13",
    "Topic :: Software Development :: Code Generators",
]

# === 核心依赖 ===
dependencies = [
    "openai>=1.30.0",           # OpenAI 兼容 API 客户端
    "rich>=13.7.0",             # 终端富文本渲染
    "tiktoken>=0.7.0",          # Token 计数
    "httpx>=0.27.0",            # 异步 HTTP 客户端 (MCP SSE/HTTP)
    "markdownify>=0.12.0",      # HTML → Markdown 转换 (web_fetch)
    "pydantic>=2.7.0",          # 数据校验与配置 Schema
    "qdrant-client>=1.9.0",     # 向量数据库 (内嵌模式)
    "pyyaml>=6.0",              # YAML 配置解析
]

# === CLI 入口点 ===
[project.scripts]
codecli = "codecli.cli:main"

# === 可选依赖组 ===
[project.optional-dependencies]
dev = [
    "pytest>=8.2.0",
    "pytest-asyncio>=0.23.0",
    "pytest-cov>=5.0.0",
    "pytest-mock>=3.14.0",
    "mypy>=1.10.0",
    "ruff>=0.4.0",
    "pre-commit>=3.7.0",
]
local-embedding = [
    "sentence-transformers>=3.0.0",  # 本地 Embedding 模型 (可选)
]

[project.urls]
Homepage = "https://github.com/codecli/codecli"
Repository = "https://github.com/codecli/codecli"
Documentation = "https://codecli.dev/docs"

# === 工具配置 ===
[tool.hatch.build.targets.wheel]
packages = ["codecli"]
```

### 2.3 常用 uv 命令

```bash
# 创建虚拟环境并安装依赖
uv venv
uv pip install -e ".[dev]"

# 添加新依赖
uv pip install <package>

# 同步依赖 (从 pyproject.toml)
uv pip install -e ".[dev]"

# 运行项目
uv run python -m codecli

# 运行测试
uv run pytest

# 生成 lock 文件 (可选，用于 CI 一致性)
uv pip compile pyproject.toml -o requirements.lock
```

---

## 3. 核心依赖详解

### 3.1 依赖总览

| 包名 | 版本约束 | 用途 | 层级 |
|------|----------|------|------|
| **openai** | `>=1.30.0` | OpenAI 兼容 API 客户端（Chat Completions + Function Calling + Streaming） | LLM 接口层 |
| **rich** | `>=13.7.0` | 终端 Markdown 渲染、代码高亮、Spinner、Progress Bar、Diff、Table | UI 层 |
| **tiktoken** | `>=0.7.0` | OpenAI 模型的精确 Token 计数 | 上下文管理层 |
| **httpx** | `>=0.27.0` | 异步 HTTP 客户端，用于 MCP SSE/Streamable HTTP 传输、web_fetch 工具 | 能力供应层 |
| **markdownify** | `>=0.12.0` | 将 HTML 页面转换为 Markdown 文本 | 能力供应层 |
| **pydantic** | `>=2.7.0` | 配置 Schema 定义、工具参数校验、API 响应模型 | 全局 |
| **qdrant-client** | `>=1.9.0` | 向量数据库（内嵌模式，无需外部服务） | 记忆层 |
| **pyyaml** | `>=6.0` | YAML 配置文件解析 | 配置层 |

### 3.2 各依赖使用规范

#### openai SDK

```python
from openai import AsyncOpenAI

# 使用 AsyncOpenAI 客户端（异步）
client = AsyncOpenAI(
    api_key=config.model.api_key,
    base_url=config.model.base_url,  # 支持任意 OpenAI 兼容端点
)

# 流式调用 + Function Calling
stream = await client.chat.completions.create(
    model=config.model.name,
    messages=messages,
    tools=tool_definitions,       # OpenAI Function Calling 格式
    stream=True,
)

async for chunk in stream:
    # 处理流式响应
    ...
```

**关键约定**:
- 始终使用 `AsyncOpenAI`，不使用同步 `OpenAI`
- `base_url` 必须可配置，以支持任意 OpenAI 兼容 Provider
- 工具定义使用标准 OpenAI Function Calling JSON Schema 格式
- 错误处理统一捕获 `openai.APIError` 及其子类

#### Rich

```python
from rich.console import Console
from rich.markdown import Markdown
from rich.syntax import Syntax
from rich.panel import Panel
from rich.live import Live
from rich.spinner import Spinner

console = Console()

# Markdown 渲染
console.print(Markdown(response_text))

# 代码高亮
console.print(Syntax(code, "python", theme="monokai"))

# 流式输出使用 Rich Live
with Live(console=console, refresh_per_second=10) as live:
    live.update(Markdown(partial_text))
```

**关键约定**:
- 全局单例 `Console` 实例
- 流式输出使用 `Rich.Live` 配合 `Markdown` 渲染
- Diff 视图使用 Rich 的 `Table` 或自定义面板，红/绿着色
- 所有状态反馈（加载中、执行中）使用 `Spinner` 或 `Progress`

#### tiktoken

```python
import tiktoken

def estimate_tokens(messages: list[dict], model: str = "gpt-4o") -> int:
    """估算消息列表的 Token 数量"""
    try:
        encoding = tiktoken.encoding_for_model(model)
    except KeyError:
        encoding = tiktoken.get_encoding("cl100k_base")  # 兜底编码

    total = 0
    for msg in messages:
        total += 4  # 每条消息的固定开销
        for key, value in msg.items():
            if isinstance(value, str):
                total += len(encoding.encode(value))
    total += 2  # 对话结尾固定开销
    return total
```

**关键约定**:
- 模型名无法匹配时，使用 `cl100k_base` 作为兜底编码
- Token 估算用于上下文预算控制，允许 ±5% 的误差
- 对于非 OpenAI 模型，使用字符数 / 4 的粗略估算作为备选

#### httpx

```python
import httpx

# 异步 HTTP 客户端（用于 MCP 和 web_fetch）
async with httpx.AsyncClient(timeout=30.0) as client:
    response = await client.get(url)

# SSE 流式读取
async with httpx.AsyncClient() as client:
    async with client.stream("GET", sse_url) as response:
        async for line in response.aiter_lines():
            if line.startswith("data: "):
                yield json.loads(line[6:])
```

**关键约定**:
- 始终使用 `httpx.AsyncClient`（异步），不使用 `requests`
- 设置合理的超时时间（默认 30s，MCP 可配置）
- MCP SSE 连接使用流式读取 (`client.stream`)

#### Pydantic v2

```python
from pydantic import BaseModel, Field

# 配置 Schema 示例
class ModelConfig(BaseModel):
    """LLM 模型配置"""
    provider: str = "openai"
    name: str = "gpt-4o"
    api_key: str = Field(..., description="API Key，支持环境变量引用 ${VAR}")
    base_url: str = "https://api.openai.com/v1"
    max_tokens: int = 8000
    temperature: float = 0.0

# 工具参数定义示例
class EditFileParams(BaseModel):
    """edit_file 工具的参数 Schema"""
    path: str = Field(..., description="文件的绝对路径或相对路径")
    old_content: str = Field(..., description="要被替换的原始代码片段（精确匹配）")
    new_content: str = Field(..., description="替换后的代码内容")
```

**关键约定**:
- 所有配置类继承 `BaseModel`
- 所有工具参数类继承 `BaseModel`，`Field` 的 `description` 用于生成 Function Calling 的 JSON Schema
- 使用 `model_validate()` 替代已废弃的 `parse_obj()`
- 配置值支持 `${ENV_VAR}` 语法引用环境变量（自行实现解析）

#### Qdrant (内嵌模式)

```python
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct

# 内嵌模式 — 无需外部服务，数据存储在本地文件
client = QdrantClient(path="~/.codecli/memory/qdrant_data")

# 创建集合
client.create_collection(
    collection_name="memories",
    vectors_config=VectorParams(size=1536, distance=Distance.COSINE),
)

# 插入向量
client.upsert(
    collection_name="memories",
    points=[
        PointStruct(
            id=uuid4().hex,
            vector=embedding_vector,  # list[float], 维度由 Embedding 模型决定
            payload={"content": "...", "project": "...", "created_at": "..."},
        )
    ],
)

# 语义搜索
results = client.search(
    collection_name="memories",
    query_vector=query_embedding,
    limit=5,
)
```

**关键约定**:
- 使用**内嵌模式** (`QdrantClient(path=...)`)，无需启动 Qdrant 服务
- 数据目录: `~/.codecli/memory/qdrant_data`
- 默认使用 `cosine` 距离度量
- 向量维度由 Embedding 模型决定（OpenAI text-embedding-3-small = 1536）

---

## 4. Embedding 模型配置

Embedding 模型用于长期记忆的向量化存储与检索。

### 4.1 默认方案：OpenAI Embedding API

```python
# 通过 openai SDK 调用
embedding_response = await client.embeddings.create(
    model="text-embedding-3-small",
    input=text,
)
vector = embedding_response.data[0].embedding  # list[float], 1536 维
```

### 4.2 可选方案：本地 Embedding 模型

安装可选依赖后可用：
```bash
uv pip install "codecli[local-embedding]"
```

```python
from sentence_transformers import SentenceTransformer

model = SentenceTransformer("all-MiniLM-L6-v2")
vector = model.encode(text).tolist()  # 384 维
```

### 4.3 配置方式

```json
{
  "memory": {
    "embedding": {
      "provider": "openai",
      "model": "text-embedding-3-small",
      "dimensions": 1536
    }
  }
}
```

```json
{
  "memory": {
    "embedding": {
      "provider": "local",
      "model": "all-MiniLM-L6-v2",
      "dimensions": 384
    }
  }
}
```

> **注意**: 切换 Embedding 模型后，需要重新生成所有向量（维度不同不兼容）。

---

## 5. 开发工具链

### 5.1 代码质量工具

| 工具 | 用途 | 配置位置 |
|------|------|----------|
| **ruff** | Linter + Formatter（替代 flake8 + black + isort） | `pyproject.toml [tool.ruff]` |
| **mypy** | 静态类型检查 (strict mode) | `pyproject.toml [tool.mypy]` |
| **pre-commit** | Git 提交前自动检查 | `.pre-commit-config.yaml` |

### 5.2 Ruff 配置

```toml
[tool.ruff]
target-version = "py311"
line-length = 100

[tool.ruff.lint]
select = [
    "E",      # pycodestyle errors
    "W",      # pycodestyle warnings
    "F",      # pyflakes
    "I",      # isort (import sorting)
    "N",      # pep8-naming
    "UP",     # pyupgrade
    "B",      # flake8-bugbear
    "A",      # flake8-builtins
    "SIM",    # flake8-simplify
    "TCH",    # flake8-type-checking
    "RUF",    # ruff-specific rules
    "ASYNC",  # flake8-async
]
ignore = [
    "E501",   # 行长度由 formatter 控制
]

[tool.ruff.lint.isort]
known-first-party = ["codecli"]

[tool.ruff.format]
quote-style = "double"
indent-style = "space"
docstring-code-format = true
```

### 5.3 Mypy 配置

```toml
[tool.mypy]
python_version = "3.11"
strict = true
warn_return_any = true
warn_unused_configs = true
disallow_untyped_defs = true
disallow_any_generics = true
check_untyped_defs = true
no_implicit_optional = true
warn_redundant_casts = true
warn_unused_ignores = true
show_error_codes = true

# 第三方库类型存根
[[tool.mypy.overrides]]
module = [
    "tiktoken.*",
    "qdrant_client.*",
]
ignore_missing_imports = true
```

### 5.4 pytest 配置

```toml
[tool.pytest.ini_options]
testpaths = ["tests"]
asyncio_mode = "auto"           # 自动检测 async 测试函数
python_files = "test_*.py"
python_functions = "test_*"
addopts = [
    "-v",
    "--tb=short",
    "--strict-markers",
    "-x",                        # 首次失败即停止
]
markers = [
    "slow: marks tests as slow (deselect with '-m \"not slow\"')",
    "integration: marks integration tests requiring external services",
]
```

### 5.5 Pre-commit 配置

```yaml
# .pre-commit-config.yaml
repos:
  - repo: https://github.com/astral-sh/ruff-pre-commit
    rev: v0.4.0
    hooks:
      - id: ruff
        args: [--fix]
      - id: ruff-format
  - repo: https://github.com/pre-commit/mirrors-mypy
    rev: v1.10.0
    hooks:
      - id: mypy
        additional_dependencies:
          - pydantic>=2.7.0
          - types-PyYAML
```

---

## 6. 代码规范与约定

### 6.1 文档字符串 (Docstring)

使用 **Google Style**:

```python
def search_and_replace(
    file_path: str,
    old_content: str,
    new_content: str,
    *,
    allow_multiple: bool = False,
) -> EditResult:
    """在文件中查找并替换指定内容。

    使用精确字符串匹配定位 old_content，并替换为 new_content。
    如果 old_content 在文件中出现多次且 allow_multiple 为 False，则抛出异常。

    Args:
        file_path: 目标文件的绝对路径或相对路径。
        old_content: 要被替换的原始内容（精确匹配，包含缩进）。
        new_content: 替换后的内容。
        allow_multiple: 是否允许替换多个匹配项。默认 False。

    Returns:
        EditResult 包含修改前后的 diff 和受影响的行号范围。

    Raises:
        FileNotFoundError: 文件不存在。
        MultipleMatchError: old_content 匹配到多处且 allow_multiple=False。
        NoMatchError: old_content 在文件中未找到匹配。
    """
```

### 6.2 命名约定

| 类型 | 风格 | 示例 |
|------|------|------|
| 模块 | snake_case | `agent_loop.py`, `file_ops.py` |
| 类 | PascalCase | `AgentLoop`, `ToolRegistry`, `ContextManager` |
| 函数/方法 | snake_case | `execute_tool()`, `estimate_tokens()` |
| 常量 | UPPER_SNAKE_CASE | `TOKEN_THRESHOLD`, `MAX_RETRIES` |
| 私有成员 | 单下划线前缀 | `_internal_state`, `_parse_response()` |
| 类型别名 | PascalCase | `ToolHandler = Callable[..., Awaitable[str]]` |

### 6.3 导入排序

由 ruff (isort) 自动管理，顺序为：
1. 标准库
2. 第三方库
3. 本项目 (`codecli.*`)

```python
from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

import httpx
from openai import AsyncOpenAI
from pydantic import BaseModel, Field
from rich.console import Console

from codecli.core.context_manager import ContextManager
from codecli.tools.base import BaseTool
```

### 6.4 错误处理约定

```python
# 自定义异常继承层次
class CodeCLIError(Exception):
    """CodeCLI 所有自定义异常的基类"""

class ToolExecutionError(CodeCLIError):
    """工具执行失败"""

class PermissionDeniedError(CodeCLIError):
    """权限被拒绝"""

class TokenBudgetExceededError(CodeCLIError):
    """Token 预算超限"""

class MCPConnectionError(CodeCLIError):
    """MCP Server 连接失败"""

class CompactionError(CodeCLIError):
    """上下文压缩失败"""
```

**约定**:
- 所有自定义异常继承 `CodeCLIError`
- 工具执行中的异常捕获后转为字符串返回给 LLM（不中断 Agent Loop）
- 系统级异常（如 Token 超限、权限拒绝）向上传播到 Agent Loop 主循环处理

### 6.5 日志约定

```python
import logging

# 模块级 logger
logger = logging.getLogger(__name__)

# 日志级别使用
logger.debug("Token count: %d", token_count)           # 调试信息
logger.info("Tool executed: %s", tool_name)             # 正常流程
logger.warning("Token budget at 80%%: %d/%d", used, total)  # 警告
logger.error("MCP server crashed: %s", error)           # 错误
```

**约定**:
- 使用标准库 `logging`，不引入第三方日志库
- 每个模块使用 `logging.getLogger(__name__)` 创建 logger
- 日志输出到文件 (`~/.codecli/logs/`) 和 stderr（可配置）
- 终端用户看到的信息通过 Rich Console 输出，不通过 logging

---

## 7. 项目目录结构与模块职责

```
codecli/
├── pyproject.toml                    # 项目元数据、依赖、工具配置
├── README.md                         # 项目说明
├── .pre-commit-config.yaml           # pre-commit 钩子配置
├── .gitignore
│
├── codecli/                          # 主包
│   ├── __init__.py                   # 版本号、包级导出
│   ├── __main__.py                   # python -m codecli 入口
│   ├── cli.py                        # CLI 参数解析 & 主入口
│   │
│   ├── core/                         # 🧠 核心控制层
│   │   ├── __init__.py
│   │   ├── agent_loop.py             # Agent Loop 主循环
│   │   ├── context_manager.py        # 上下文组装 & Token 预算
│   │   ├── compaction.py             # 压缩管道 (microcompact + auto_compact)
│   │   ├── permission.py             # 权限管理 & HITL 审批
│   │   └── system_prompt.py          # System Prompt 动态组装
│   │
│   ├── llm/                          # 🤖 LLM 接口层
│   │   ├── __init__.py
│   │   ├── client.py                 # AsyncOpenAI 封装
│   │   ├── streaming.py              # 流式响应收集 & 渲染
│   │   ├── token_counter.py          # Token 计数 (tiktoken)
│   │   └── cost_calculator.py        # 费用估算 & 模型定价表
│   │
│   ├── tools/                        # 🔧 工具层
│   │   ├── __init__.py
│   │   ├── registry.py               # 工具注册中心 (装饰器注册)
│   │   ├── base.py                   # BaseTool 抽象基类
│   │   ├── file_ops.py               # read_file, write_file, edit_file, delete_file
│   │   ├── directory_ops.py          # list_directory, search_files
│   │   ├── shell.py                  # run_command
│   │   ├── code_analysis.py          # code_symbols, project_structure
│   │   ├── web.py                    # web_fetch, web_search
│   │   └── memory_tools.py           # memory_write, memory_search, compact
│   │
│   ├── mcp/                          # 🔌 MCP 客户端层
│   │   ├── __init__.py
│   │   ├── client.py                 # MCP 客户端核心协议实现
│   │   ├── transport_stdio.py        # stdio 传输实现
│   │   ├── transport_sse.py          # SSE 传输实现
│   │   ├── transport_http.py         # Streamable HTTP 传输实现
│   │   ├── manager.py                # MCP Server 生命周期管理
│   │   └── tool_adapter.py           # MCP Tool → OpenAI Function Calling 适配
│   │
│   ├── memory/                       # 🧩 记忆层
│   │   ├── __init__.py
│   │   ├── session_memory.py         # 短期记忆 (会话内 messages 管理)
│   │   ├── project_memory.py         # 热记忆 (CODECLIMEMORY.md 读写)
│   │   ├── vector_store.py           # 冷记忆 (Qdrant 向量库封装)
│   │   ├── embedding.py              # Embedding 模型抽象 (OpenAI / 本地)
│   │   └── memory_manager.py         # 统一记忆管理器
│   │
│   ├── ui/                           # 🎨 终端 UI 层
│   │   ├── __init__.py
│   │   ├── console.py                # 全局 Console 单例 & 主题配置
│   │   ├── renderer.py               # Markdown / 代码 / 表格渲染
│   │   ├── diff_view.py              # Diff 视图渲染 & 确认交互
│   │   ├── input_handler.py          # 用户输入处理 (多行、历史、斜杠命令)
│   │   ├── streaming_display.py      # 流式输出 Live 渲染
│   │   └── status.py                 # Spinner / Progress Bar 状态反馈
│   │
│   ├── config/                       # ⚙️ 配置层
│   │   ├── __init__.py
│   │   ├── loader.py                 # 多层级配置加载 & 合并
│   │   ├── schema.py                 # Pydantic 配置 Schema
│   │   ├── defaults.py               # 默认配置值
│   │   └── env.py                    # 环境变量解析 (${VAR} 语法)
│   │
│   ├── persistence/                  # 💾 持久化层
│   │   ├── __init__.py
│   │   ├── session_store.py          # 会话 JSON 文件存取
│   │   └── cost_tracker.py           # 费用跟踪 & 历史统计
│   │
│   └── exceptions.py                 # 🚨 自定义异常定义
│
└── tests/                            # 🧪 测试
    ├── conftest.py                   # 共享 fixtures
    ├── core/
    │   ├── test_agent_loop.py
    │   ├── test_context_manager.py
    │   ├── test_compaction.py
    │   └── test_permission.py
    ├── tools/
    │   ├── test_file_ops.py
    │   ├── test_shell.py
    │   └── test_registry.py
    ├── llm/
    │   ├── test_client.py
    │   └── test_token_counter.py
    ├── mcp/
    │   └── test_client.py
    ├── memory/
    │   ├── test_vector_store.py
    │   └── test_memory_manager.py
    └── config/
        └── test_loader.py
```

---

## 8. 系统架构与设计模式

> **注意**: 有关核心组件的类接口、设计模式（如工具注册、配置加载）、状态机以及完整的运行时数据流，已统一移至架构文档。
> **详见**: 请参考 [architecture.md](./architecture.md)。

---

## 9. 测试策略

### 9.1 测试框架

| 工具 | 版本 | 用途 |
|------|------|------|
| **pytest** | `>=8.2.0` | 测试运行器 |
| **pytest-asyncio** | `>=0.23.0` | 异步测试支持 |
| **pytest-cov** | `>=5.0.0` | 测试覆盖率 |
| **pytest-mock** | `>=3.14.0` | Mock 工具 |

### 9.2 测试分层

| 层级 | 覆盖范围 | 运行条件 |
|------|----------|----------|
| **单元测试** | 单个函数/类的逻辑正确性 | 每次提交 |
| **集成测试** | 模块间交互（如 Agent Loop + Tools） | 每次 PR |
| **E2E 测试** | 完整用户场景（需要真实 LLM API） | 手动 / CI (标记 `@pytest.mark.integration`) |

### 9.3 Mock 策略

```python
# LLM API 调用统一 mock
@pytest.fixture
def mock_llm_client(mocker):
    """Mock AsyncOpenAI 客户端"""
    client = mocker.AsyncMock(spec=AsyncOpenAI)
    # 配置返回值...
    return client

# 文件系统操作使用 tmp_path fixture
@pytest.fixture
def workspace(tmp_path):
    """创建临时工作目录"""
    (tmp_path / "test.py").write_text("print('hello')")
    return tmp_path
```

### 9.4 测试命令

```bash
# 运行全部测试
uv run pytest

# 运行并显示覆盖率
uv run pytest --cov=codecli --cov-report=term-missing

# 只运行单元测试 (排除集成测试)
uv run pytest -m "not integration"

# 运行特定模块
uv run pytest tests/core/test_agent_loop.py -v
```

---

## 10. CI/CD 流水线 (建议)

### 10.1 GitHub Actions 工作流

```yaml
# .github/workflows/ci.yml
name: CI

on:
  push:
    branches: [main]
  pull_request:
    branches: [main]

jobs:
  lint:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v3
      - run: uv pip install -e ".[dev]"
      - run: uv run ruff check .
      - run: uv run ruff format --check .
      - run: uv run mypy codecli/

  test:
    runs-on: ${{ matrix.os }}
    strategy:
      matrix:
        os: [ubuntu-latest, windows-latest, macos-latest]
        python-version: ["3.11", "3.12", "3.13"]
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v3
        with:
          python-version: ${{ matrix.python-version }}
      - run: uv pip install -e ".[dev]"
      - run: uv run pytest --cov=codecli -m "not integration"
```

---

## 11. 开发工作流

### 11.1 环境搭建

```bash
# 1. 克隆项目
git clone <repo_url>
cd codecli

# 2. 安装 uv (如果未安装)
# Windows:
powershell -c "irm https://astral.sh/uv/install.ps1 | iex"
# macOS/Linux:
curl -LsSf https://astral.sh/uv/install.sh | sh

# 3. 创建虚拟环境并安装依赖
uv venv
uv pip install -e ".[dev]"

# 4. 安装 pre-commit 钩子
uv run pre-commit install

# 5. 验证安装
uv run pytest
uv run codecli --help
```

### 11.2 日常开发命令

```bash
# 运行项目
uv run python -m codecli

# 代码格式化
uv run ruff format .

# 代码检查
uv run ruff check . --fix

# 类型检查
uv run mypy codecli/

# 运行测试
uv run pytest -v

# 查看测试覆盖率
uv run pytest --cov=codecli --cov-report=html
# 打开 htmlcov/index.html 查看

# 全部检查 (提交前)
uv run ruff check . && uv run ruff format --check . && uv run mypy codecli/ && uv run pytest
```

### 11.3 Git 约定

**分支命名**:
- `main` — 稳定主分支
- `feat/<feature-name>` — 功能分支
- `fix/<bug-description>` — 修复分支
- `refactor/<scope>` — 重构分支

**Commit 消息格式** (Conventional Commits):
```
<type>(<scope>): <description>

feat(tools): add edit_file tool with search-and-replace
fix(agent-loop): prevent infinite retry on same error
refactor(memory): extract embedding logic to separate module
docs(readme): add installation instructions
test(tools): add unit tests for file_ops
```

---

## 12. 关键约束与注意事项

### 12.1 绝对禁止

- ❌ 使用 LangChain、LangGraph、AutoGPT、CrewAI 等 Agent 框架
- ❌ 在异步上下文中使用同步阻塞调用 (`requests`, `time.sleep()`)
- ❌ 硬编码 API Key 或敏感信息
- ❌ 使用 `eval()` / `exec()` 执行用户输入
- ❌ 忽略类型标注（所有公开 API 必须有完整 type hints）

### 12.2 强制要求

- ✅ 所有 I/O 操作使用 `async/await`
- ✅ 所有配置和工具参数使用 Pydantic Model 定义
- ✅ 所有公开函数/类必须有 Google Style docstring
- ✅ 新增功能必须附带单元测试
- ✅ 代码提交前必须通过 ruff + mypy 检查
- ✅ 文件编辑操作必须创建备份（支持 undo）

### 12.3 性能指标引用

性能目标的单一事实来源是 [requirements.md](./requirements.md) 的非功能需求。技术文档只约束实现方式；如需说明性能预算如何在组件间分摊，应记录到 [architecture.md](./architecture.md)。

---

## 13. 版本兼容性矩阵

| 依赖 | 最低版本 | 测试版本 | 说明 |
|------|----------|----------|------|
| Python | 3.11 | 3.11, 3.12, 3.13 | 3.11 为最低要求 |
| openai | 1.30.0 | latest | Function Calling 需要较新版本 |
| rich | 13.7.0 | latest | Live 组件需要较新版本 |
| tiktoken | 0.7.0 | latest | — |
| httpx | 0.27.0 | latest | 异步流式支持 |
| markdownify | 0.12.0 | latest | HTML 转 Markdown |
| pydantic | 2.7.0 | latest | v2 API |
| qdrant-client | 1.9.0 | latest | 内嵌模式支持 |
| ruff | 0.4.0 | latest | 开发依赖 |
| mypy | 1.10.0 | latest | 开发依赖 |
| pytest | 8.2.0 | latest | 开发依赖 |
