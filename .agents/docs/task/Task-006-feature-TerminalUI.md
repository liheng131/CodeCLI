# Task-006-feature-TerminalUI

## 元数据

| 字段 | 值 |
|------|-----|
| **任务类型** | feature |
| **状态** | done |
| **前置依赖** | [Task-005-feature-TokenAndCost] |
| **影响范围** | AgentLoop, Application |
| **返工次数** | 1 |

---

## 1. 任务目标

实现 CodeCLI 的终端 UI 基础层（即 `plan.md` 中的 T06）。本模块作为 Layer 1 的核心，将负责提供所有向用户输出富文本的能力，也是整个应用后续与用户视觉交互的基础。
具体能力包括：
1. **全局 Console 单例**：提供一个统一配置的 `Rich.Console` 实例，以防多处实例化导致输出紊乱。
2. **Renderer (渲染器)**：封装常用的 Markdown 渲染、代码高亮（使用 `monokai` 主题）及表格渲染逻辑。
3. **StreamingDisplay (流式显示器)**：使用 `Rich.Live` 封装一个上下文管理器，支持文本的逐字追加渲染，并能在 LLM 停止输出并执行工具调用时，无缝切换为状态反馈的 Spinner。

---

## 2. 约束边界

- **依赖约束**:
  - 强制仅使用 `rich>=13.7.0` 库处理所有的终端渲染，禁止引入 `prompt_toolkit` 或 `curses` 等其他库。
- **架构约束**:
  - `codecli/ui/console.py`: 维护全局单例。
  - `codecli/ui/renderer.py`: 提供静态内容的格式化。
  - `codecli/ui/streaming.py`: 提供流式和动态状态变更功能。
  - 上述模块严禁直接依赖 Layer 2 (AgentLoop) 或 Layer 4 (Tools)，以保持纯粹的 UI 层定位。
- **配置约束**:
  - `Console` 初始化应使用默认的 `color_system` 检测机制，不强制硬编码 `truecolor`。

---

## 3. 验收标准

### 行为验收（功能场景）

- [ ] **全局 Console**：在不同文件中导入的 `console` 应该是同一个实例，确保终端缓冲区的一致性。
- [ ] **Renderer**：给定一段包含代码块（如 Python 语法）的 Markdown 文本，能正确使用 `monokai` 主题输出带有高亮边框的终端富文本对象。
- [ ] **StreamingDisplay**：提供 `append_text(text: str)` 接口，当传入新文本时，屏幕显示能够平滑刷新。
- [ ] **状态反馈切换**：在 `StreamingDisplay` 运行期间，提供 `update_status(status_text: str)` 接口，可以在文本下方或替换当前活动行显示 Spinner（如“⠋ 正在读取文件...”）。当恢复文本输出时能继续之前的内容。

### 质量门禁（硬指标）

- [ ] **单元测试覆盖**：在 `tests/ui/` 目录下编写对应单元测试。需使用 `console.export_text()` 或 `mock` 等方式验证 `Renderer` 和 `StreamingDisplay` 逻辑是否正确被调用。
- [ ] **文档与规范**：所有公共类和方法包含 Google Style Docstrings。

---

## 4. 设计方案

### 4.1 接口与类设计

#### 1. `codecli/ui/console.py`

```python
from rich.console import Console

# 全局唯一实例，默认配置以自动适配系统色彩
console = Console()
```

#### 2. `codecli/ui/renderer.py`

```python
from rich.markdown import Markdown
from rich.syntax import Syntax
from rich.table import Table

class Renderer:
    """提供统一的格式化输出对象封装。"""
    
    @staticmethod
    def render_markdown(text: str) -> Markdown:
        """渲染 Markdown 文本，默认代码高亮主题为 monokai。"""
        # TODO: 需设置 code_theme="monokai"
        pass
        
    @staticmethod
    def render_syntax(code: str, lexer_name: str) -> Syntax:
        """独立渲染代码片段。"""
        pass
        
    @staticmethod
    def render_table(title: str, columns: list[str], rows: list[list[str]]) -> Table:
        """渲染简单的表格。"""
        pass
```

#### 3. `codecli/ui/streaming.py`

```python
from __future__ import annotations

import logging
from contextlib import contextmanager
from typing import Generator

from rich.live import Live
from rich.spinner import Spinner
from rich.console import Group, RenderableType

from codecli.ui.console import console
from codecli.ui.renderer import Renderer

class StreamingDisplay:
    """处理大模型流式输出与工具调用状态的实时显示器。"""
    
    def __init__(self) -> None:
        self.text_content: str = ""
        self.status_message: str | None = None
        self._live: Live | None = None

    def append_text(self, text: str) -> None:
        """追加流式文本并触发渲染刷新。"""
        self.text_content += text
        self._refresh()

    def update_status(self, status: str | None) -> None:
        """更新当前工具运行状态。传入 None 时表示清除状态（恢复纯文本显示）。"""
        self.status_message = status
        self._refresh()

    def _get_renderable(self) -> RenderableType:
        """内部方法：组装当前要渲染的对象（文本 Markdown + 尾部的 Spinner）。"""
        renderables: list[RenderableType] = []
        if self.text_content:
            renderables.append(Renderer.render_markdown(self.text_content))
            
        if self.status_message:
            # 使用 Spinner 搭配状态信息
            renderables.append(Spinner("dots", text=self.status_message))
            
        return Group(*renderables)

    def _refresh(self) -> None:
        """刷新 Live 视图。"""
        if self._live and self._live.is_started:
            self._live.update(self._get_renderable())

    @contextmanager
    def run(self) -> Generator[StreamingDisplay, None, None]:
        """作为上下文管理器使用，启动 Rich.Live。"""
        self._live = Live(self._get_renderable(), console=console, refresh_per_second=10)
        try:
            with self._live:
                yield self
        finally:
            self._live = None
            self.text_content = ""
            self.status_message = None
```

### 4.2 开发交接说明 (给开发 Agent)

- **核心动作 1**：你需要在 `codecli/ui/console.py` 提供单例 `console`。
- **核心动作 2**：你需要在 `codecli/ui/renderer.py` 实现各静态工厂方法，务必注意 Markdown 主题的配置。
- **核心动作 3**：你需要在 `codecli/ui/streaming.py` 实现流式状态切换，这是此任务的重点难点。
- **核心动作 4**：你需要在 `tests/ui/test_ui.py` 中验证渲染。可以利用 Rich Console 提供的拦截、模拟功能（或 `pytest-mock`）来确保各组件未产生崩溃。
- **注意**：测试不要直接使用真实的 `Live` 阻塞输出太久，可以直接调用 `_get_renderable` 来验证状态组合是否正确。

---

## 5. 测试策略 (供开发 Agent 参考)

```text
# Renderer 测试
Given: Markdown 文本 "```python\nprint('hello')\n```"
When: 调用 Renderer.render_markdown()
Then: 返回 rich.markdown.Markdown 对象，且它的 code_theme 参数验证为 'monokai'

# StreamingDisplay 测试
Given: StreamingDisplay 实例化
When: 
  1. 调用 append_text("Hello ")
  2. 调用 append_text("World")
Then: _get_renderable() 应当返回一个仅包含 Markdown ("Hello World") 的 Group

Given: 同一个 StreamingDisplay
When: 
  3. 调用 update_status("正在执行读取...")
Then: _get_renderable() 应当返回包含 Markdown 和 Spinner 的 Group

When: 
  4. 调用 update_status(None)
Then: _get_renderable() 应当再次只返回包含 Markdown 的 Group
```

---

## 6. 实现记录

- **改动文件**：
  - `codecli/ui/console.py`: 创建了全局 `console` 单例。
  - `codecli/ui/renderer.py`: 实现了 `Renderer` 静态工厂类，提供 Markdown、语法高亮和表格渲染，并固定为 `monokai` 主题。
  - `codecli/ui/streaming.py`: 实现了 `StreamingDisplay` 类，作为上下文管理器集成 `Rich.Live`，并在文字追加与工具 Spinner 之间平滑组合。
  - `tests/ui/test_ui.py`: 编写了单元测试。
- **设计偏差说明**：无偏差。完全遵循设计方案与 UI 层约束。
- **物理凭证**：
  ```text
  ============================= test session starts =============================
  platform win32 -- Python 3.14.5, pytest-9.0.3, pluggy-1.6.0
  rootdir: D:\zuomian\future\orzcor-obsidian\10_Project\CodeCLi
  configfile: pyproject.toml
  plugins: anyio-4.13.0, asyncio-1.4.0, cov-7.1.0, mock-3.15.1
  asyncio: mode=Mode.STRICT, debug=False, asyncio_default_fixture_loop_scope=None, asyncio_default_test_loop_scope=function
  collected 5 items
  
  tests\ui\test_ui.py .....                                                [100%]
  
  ============================== 5 passed in 0.25s ==============================
  ```

**第1次返工记录**:
- 修复了 `tests/ui/test_ui.py` 中未使用的导入 `import pytest`，解决了 Linter 的警告 `F401`。
- 执行了针对 `codecli/ui/` 和 `tests/ui/` 目录的 `ruff check`，结果全部通过（All checks passed!），完全符合代码规范。

## 7. 审阅记录

### 第 1 次审阅 (返工前)

**结论**: 不通过 (打回)
**下一状态**: `review_failed_dev`

**缺陷报告**:
- **缺陷 1 (开发问题)**: 
  - **描述**: `tests/ui/test_ui.py` 的第 3 行存在未使用的导入 `import pytest`。
  - **证据**: `ruff check` 运行报错 `F401 [*] pytest imported but unused`。
  - **归因**: **开发问题**。由于开发过程没有使用 `ruff --fix` 清理无用引入，未完全达到代码质量标准要求。

---

### 第 2 次审阅 (返工后)

**结论**: 通过
**最终状态**: `done`

**复核说明**:
- 开发已修复遗留的无用导入，`ruff check` 报错消除。
- 回归测试与 MyPy 类型检查均100%通过，无新引入问题。
- 代码符合规范，流式渲染与样式模块按设计方案正常实现。
