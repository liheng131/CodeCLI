# Task-001-feature-项目初始化

## 元数据

| 字段 | 值 |
|------|-----|
| **任务类型** | feature |
| **状态** | done |
| **前置依赖** | 无 |
| **影响范围** | 无 |
| **返工次数** | 0 |
| **创建时间** | 2026-06-04 |
| **最后更新** | 2026-06-04 |

---

## 1. 任务目标

> 从 plan.md 提取的任务意图，明确"做什么"和"为什么做"。必须具体、可衡量。

建立 CodeCLI 的可运行空项目骨架。包括创建项目目录结构、`pyproject.toml`、所有包的 `__init__.py`、`.gitignore` 和 `README.md`，并基于架构规范创建核心的空模块文件（每个文件仅包含模块 docstring）。这是所有后续开发的基础，验证了虚拟环境、依赖安装以及核心脚手架是否可用。

---

## 2. 约束边界

> 硬性约束。设计 Agent 在设计前填写，开发 Agent 必须严格遵守。

- **业务与性能约束**: 无
- **安全与权限约束**: 无
- **架构与技术约束**: 
  - 严格遵循 `architecture.md` §5 的源代码目录结构。
  - 使用 `hatchling` 和 `uv` 进行构建，遵守 `tech.md` §2.2 中提供的 `pyproject.toml` 模板。
  - 每个 Python 文件首行必须包含 `from __future__ import annotations`，并附带模块级别的 Google Style Docstring。
- **兼容性约束**: `uv pip install -e ".[dev]"` 必须成功运行。
- **可观测性约束**: 无
- **错误处理约束**: 无
- **不做什么**: 不包含任何模块的实际业务逻辑实现，不引入任何多余的第三方包。

---

## 3. 验收标准

### 行为验收（功能场景）

- [ ] **项目安装**: `uv pip install -e ".[dev]"` 成功运行，无报错。
- [ ] **CLI 入口测试**: `python -m codecli --help` 能够正常输出基础帮助信息（即使只有一行输出）。

### 质量门禁（硬指标）

- [ ] **测试覆盖场景**: 不需要针对业务逻辑编写测试，但需验证核心目录结构（如 `tests/` 下包含对应的子模块）。
- [ ] **性能基线**: 无
- [ ] **回归保护**: 无

---

## 4. 设计方案

### 4.1 架构定位

本项目初始化的工作覆盖了所有的 Layer，它是在为 `architecture.md` 所述的五层架构创建物理文件载体。

### 4.2 组件分解

需建立或配置以下核心文件及目录：

1. **项目根目录文件:**
   - `pyproject.toml`：遵循 `tech.md` 给出的完整模板配置。
   - `.gitignore`：包含对 `.venv`, `__pycache__`, `.pytest_cache`, `.codecli/` 运行日志、IDE配置等常见的过滤。
   - `README.md`：加入初步项目名称和一句话说明。

2. **源代码骨架 (`codecli/`):**
   - `__init__.py`, `__main__.py`, `cli.py`, `app.py`, `exceptions.py`
   - `core/`：`__init__.py`, `agent_loop.py`, `context_manager.py`, `compaction.py`, `permission.py`
   - `llm/`：`__init__.py`, `client.py`
   - `tools/`：`__init__.py`, `base.py`, `registry.py`
   - `mcp/`：`__init__.py`, `manager.py`, `transport.py`
   - `memory/`：`__init__.py`, `memory_manager.py`, `project_memory.py`, `vector_store.py`, `embedding.py`
   - `ui/`：`__init__.py`, `console.py`, `renderer.py`, `display.py`, `input.py`
   - `config/`：`__init__.py`, `loader.py`, `models.py`
   - `persistence/`：`__init__.py`, `session.py`, `cost.py`

3. **测试源码骨架 (`tests/`):**
   - `__init__.py` 以及对应以上各个模块的测试空目录：`core`, `llm`, `tools`, `mcp`, `memory`, `ui`, `config`, `persistence`。

### 4.3 数据流

无

### 4.4 接口定义

在 `cli.py` 定义基础入口：
```python
def main() -> None:
    """CLI 入口点"""
    print("CodeCLI MVP v1.0 Initialized")
```
在 `__main__.py` 中调用：
```python
from codecli.cli import main
if __name__ == "__main__":
    main()
```

### 4.5 错误处理

无。如果依赖安装失败应暴露原始错误。

### 4.6 边界情况

确保 `.gitignore` 的过滤范围足够广，以防止开发测试过程中生成的文件意外被 git tracked。

### 4.7 开发交接说明

- **关键实现路径**: 先创建并验证 `pyproject.toml`；然后批量建立目录及空文件。推荐直接使用命令行或者脚本在项目根目录下快速生成所需结构。
- **设计中的取舍**: 除了 `__main__.py` 和 `cli.py` 提供一行 `print` 输出用于测试验证外，其余所有文件只要包含 `from __future__ import annotations` 及 `"""模块说明"""` 即可，**无需**填充 `import` 或者类定义，留给后续任务完成。

---

## 5. 测试策略

### 正常场景

```text
Given: 一个干净的项目根目录
When: 执行 `uv pip install -e ".[dev]"`
Then: 安装成功

Given: 项目成功安装依赖后
When: 在终端中运行 `python -m codecli --help` (或由于脚本注册直接运行 `codecli --help`，如果没有使用argparse暂只要求输出内容)
Then: 控制台输出 "CodeCLI MVP v1.0 Initialized"
```

---

## 6. 实现记录

**改动文件表与锚点**:
- `pyproject.toml` (新增): 根据技术栈规范创建
- `.gitignore` (新增): 添加忽略规则
- `README.md` (新增): 添加简介
- `codecli/__init__.py` 等各目录下的空骨架模块 (新增): 每个包含模块说明
- `codecli/cli.py` (新增): 定义了 `main()` 输出初始化信息
- `codecli/__main__.py` (新增): 调用了 `cli.main()`
- `tests/` 下各目录的骨架模块 (新增)

**设计偏差说明**:
完全遵循设计方案要求，通过自动化脚本生成所有文件，未出现设计偏差。

**测试覆盖范围**:
无实际业务逻辑，测试仅通过 `uv run python -m codecli --help` 进行端到端验证，符合验收标准要求。

**物理凭证 (终端日志)**:
```text
> uv pip install -e ".[dev]"
Resolved 64 packages in 2.02s
   Building codecli @ file:///D:/zuomian/future/orzcor-obsidian/10_Project/CodeCLi
      Built codecli @ file:///D:/zuomian/future/orzcor-obsidian/10_Project/CodeCLi
Prepared 1 package in 3.49s
Installed 1 package in 119ms
 ~ codecli==0.1.0 (from file:///D:/zuomian/future/orzcor-obsidian/10_Project/CodeCLi)

> uv run python -m codecli --help
CodeCLI MVP v1.0 Initialized
```

## 7. 审阅记录

- **审阅结果**: 通过
- **审查维度检查**:
  - [x] 需求合规性：`uv pip install` 与 CLI 测试端到端验证通过，符合验收标准。
  - [x] 设计合规性：项目骨架和所有子目录创建正确，与 `architecture.md` 完全一致。
  - [x] 代码质量：所有模块成功添加了 `from __future__ import annotations` 及模块说明。
  - [x] 测试质量：已检查终端物理日志凭证，作为纯初始化任务无需额外的单元测试。
  
（审阅 Agent 已签署通过）

---

## 8. 影响分析

（本任务为 Feature 初始搭建，无下游依赖影响）
