# CodeCLI — 智能 CLI 编程 Agent 需求文档

> **版本**: v1.0 (MVP — 单体完整版)
> **创建日期**: 2026-06-01
> **定位**: 一款纯粹、高效、完全基于命令行终端（CLI）的智能编程 Agent。摆脱臃肿的现成框架（如 LangChain 等），通过完全自研的 Agent Loop 提供极致的性能与上下文控制力。

---

## 1. 产品概述

### 1.1 核心价值

- 深入用户本地开发流，提供无缝的代码编写、重构与问题排查体验
- 极高的系统扩展性（MCP 协议）
- 精确的上下文管理与记忆系统，突破大模型上下文窗口限制
- 完善的安全机制，确保 Agent 自主运行不会造成不可逆破坏

### 1.2 技术约束边界

本需求文档只记录会影响产品能力与验收结果的技术约束：

- MVP 是本地 CLI 应用，不提供 Web UI 或后台 SaaS 服务
- Agent Loop 必须自研，不引入第三方 Agent 框架
- 所有对外 I/O 必须异步执行，避免阻塞交互体验
- LLM 与工具调用需采用结构化协议，保证工具调度可解析、可追踪、可恢复
- 会话、配置、记忆等数据必须优先本地持久化，用户可理解其存储位置
- MCP 是核心扩展能力，MVP 需要支持本地与远程 MCP Server

> **详见**: 语言、依赖、版本、构建工具和代码规范，请参考 [tech.md](./tech.md)。

### 1.3 版本规划

| 阶段 | 范围 | 目标 |
|------|------|------|
| **MVP (v1.0)** | 单体完整版 | 核心 Agent Loop + 全套工具链 + 记忆 + 配置 + MCP + 安全 |
| **v2.0** | 多智能体 | Subagent 派发 + Teammate 协作 + 消息总线 |
| **v3.0** | 生态完善 | Skills 系统 + Worktree 隔离 + 沙箱模式 |

---

## 2. 系统架构

本系统由交互与安全层、中枢神经层、上下文管理层、能力供应层和持久化层五个核心层级构成。

> **详见**: 完整的架构图、层间依赖关系及组件设计，请参考 [architecture.md](./architecture.md)。

---

## 3. 功能需求详述

### 3.1 终端交互与 UI 表现

为开发者提供符合现代极客审美的终端交互体验。

#### 3.1.1 富文本渲染

- **Markdown 渲染**: 使用 Rich 库原生渲染 Agent 的 Markdown 输出，包括标题、列表、粗体/斜体、代码块等
- **代码高亮**: 代码块自动检测语言并进行语法着色
- **表格渲染**: 结构化数据自动以终端表格形式展示

#### 3.1.2 流式输出 (Streaming)

- **实时字符流**: LLM 响应以流式方式实时打印到终端，不等待完整响应
- **Tool Call 实时展示**: 当模型决定调用工具时，实时显示正在调用的工具名称和参数摘要
- **Thinking 流展示**: 如果模型支持 extended thinking（如 Claude），以折叠/展开方式展示思考过程

#### 3.1.3 Diff 视图

- **代码变更预览**: 在修改文件前，提供清晰的代码增删对比（红/绿 Diff 高亮）
- **变更确认**: 支持用户一键确认 (Y) 或拒绝 (N) 代码变更
- **批量变更**: 多文件变更时支持逐个审查或全部接受

#### 3.1.4 状态反馈

- **异步加载动画**: Spinner 实时展示 Agent 当前正在执行的操作（"正在分析代码…"、"正在写入文件…"）
- **进度条**: 长时间操作（如大文件分析）显示进度条
- **Token 消耗实时显示**: 每轮对话后显示本次 Token 消耗和累计消耗

#### 3.1.5 输入交互

- **多行输入**: 支持多行输入模式，方便粘贴代码片段
- **历史命令**: 支持上下箭头回溯历史输入
- **斜杠命令**: 支持 `/help`、`/compact`、`/clear`、`/config`、`/cost` 等内置命令
- **快捷键**: Ctrl+C 中断当前操作、Ctrl+D 退出会话

---

### 3.2 权限与安全系统

#### 3.2.1 分级权限控制

权限分为以下层级，从低到高：

| 权限级别 | 操作范围 | 是否需要审批 |
|----------|----------|--------------|
| **read_file** | 读取文件内容 | 默认允许，可配置限制路径 |
| **write_file** | 创建/修改/删除文件 | 首次写入新路径时需审批，已授权路径自动放行 |
| **execute_command** | 执行 Shell 命令 | 白名单命令自动放行，其他需审批 |
| **network_access** | 网络请求（curl/fetch/pip 等） | 始终需要审批 |

#### 3.2.2 路径级 Scope 控制

- **工作目录限制**: Agent 默认只能操作当前工作目录及其子目录
- **路径白名单**: 可配置允许访问的额外路径
- **路径黑名单**: 可配置绝对禁止访问的路径（如 `~/.ssh`、`~/.aws`）

#### 3.2.3 命令安全

- **命令白名单**: 预定义安全命令列表（`git`、`ls`、`cat`、`grep`、`find` 等），自动放行
- **危险命令拦截**: `rm -rf`、`sudo`、`chmod 777`、环境变量修改等危险命令，强制 HITL 审批
- **命令前缀匹配**: 支持按命令前缀授权（如授权 `git` 则 `git add`、`git commit` 等都自动放行）

#### 3.2.4 HITL (Human-in-the-Loop) 审批

- **审批交互**: 需要审批的操作暂停执行，在终端显示操作详情并等待 `[Y/n]` 确认
- **持久化授权**: 用户可选择"本次会话始终允许"或"仅本次允许"
- **审批超时**: 可配置超时时间，超时自动拒绝

---

### 3.3 核心控制循环 (Agent Loop)

#### 3.3.1 循环行为

Agent Loop 采用**模型驱动的自主循环**模式：所有行为决策完全交给 LLM，程序仅负责执行和管道控制。

- 每轮调用 LLM 前必须确保上下文未超过预算，必要时触发压缩
- LLM 可直接返回最终回答，也可请求一个或多个工具调用
- 每个工具调用必须先经过权限检查；用户拒绝时，拒绝结果注入上下文而不是崩溃退出
- 工具执行异常必须作为字符串结果返回给 LLM，使 Agent 有机会自愈
- 工具结果写回消息历史后继续循环，直到 LLM 给出最终回答或系统触发熔断

> **接口契约**: 循环状态机、消息格式、组件交互和伪代码归属 [architecture.md](./architecture.md)。

#### 3.3.2 错误自愈与熔断

- **自动重试**: 工具执行报错时，错误信息（stderr）自动注入上下文，LLM 自行分析并修复
- **最大重试次数**: 同一工具连续失败超过 N 次（默认 3 次）触发熔断
- **Token 预算**: 单次任务设置 Token 消耗上限（可配置），超限强制终止并报告
- **循环检测**: 检测 Agent 是否陷入重复操作循环，超过阈值时强制终止
- **优雅退出**: 熔断时保存当前进度，输出失败摘要，交还控制权给用户

#### 3.3.3 System Prompt 组装

系统提示词由以下部分动态组装：

```
[Base System Prompt]        ← 内置的 Agent 基础指令
[Project Memory]            ← 项目级记忆文件 (CODECLIMEMORY.md)
[User Custom Prompt]        ← 用户自定义系统提示词 (.codeclirules)
[Tool Definitions]          ← 当前已注册的工具描述
[Active Context]            ← 当前工作目录、打开的文件等环境信息
```

---

### 3.4 记忆与上下文管理

#### 3.4.1 短期记忆 (Session Memory)

当前会话的流式上下文管理：

- **消息队列维护**: 维护完整的 `messages` 列表（system / user / assistant / tool）
- **Token 估算**: 基于 tiktoken 或字符数估算，实时跟踪当前上下文 Token 数
- **microcompact（规则化压缩）**:
  - 截断过长的工具输出（保留前 N 行 + 后 N 行 + 省略提示）
  - 合并连续的相同类型消息
  - 删除已确认的 Diff 预览内容
- **auto_compact（LLM 摘要压缩）**:
  - 当 Token 总量超过阈值（如模型上下文窗口的 70%）时触发
  - 调用 LLM 对历史消息生成结构化摘要
  - 用摘要替换原始消息，保留最近 N 轮对话原文
  - 摘要格式包含：已完成的任务、关键决策、当前进度、待处理问题
- **手动压缩**: 用户可通过 `/compact` 命令主动触发压缩

#### 3.4.2 长期记忆 (Long-term Memory)

跨会话的持久化知识存储，采用分层架构：

**热记忆层（文件系统）**:

- **项目级记忆文件** (`CODECLIMEMORY.md`):
  - 放置在项目根目录
  - Agent 每次启动时自动读取
  - 内容包括：项目架构说明、编码规范、常见问题解决方案、用户偏好
  - Agent 可自主更新此文件（需用户确认）
- **全局记忆文件** (`~/.codeclimemory.md`):
  - 跨项目的通用记忆
  - 用户的通用编码偏好、常用工具链配置等

**冷记忆层（语义检索存储）**:

- **存储能力**: 支持本地语义向量检索，无需用户单独维护外部数据库服务
- **记忆内容**: 历史会话的关键解决方案、报错修复记录、项目特定知识
- **检索机制**: 每次新会话开始时，基于用户输入进行语义检索，注入前 K 条相关记忆
- **记忆更新**: 会话结束时，自动提取关键知识点存入向量库

> **技术选型**: 具体向量库、Embedding Provider 与维度配置见 [tech.md](./tech.md)。

#### 3.4.3 会话持久化与恢复

- **自动保存**: 每轮对话后自动保存会话状态到 JSON 文件
- **会话目录**: `~/.codecli/sessions/<session_id>.json`
- **会话恢复**: 启动时可选择恢复历史会话（`codecli --resume <session_id>` 或 `codecli --resume-last`）
- **会话列表**: `/sessions` 命令查看历史会话列表（包含时间、摘要、Token 消耗）
- **会话存储结构**:
  ```json
  {
    "session_id": "uuid",
    "created_at": "ISO8601",
    "updated_at": "ISO8601",
    "model": "model_name",
    "working_directory": "/path/to/project",
    "messages": [...],
    "total_tokens": 12345,
    "total_cost_usd": 0.15,
    "summary": "自动生成的会话摘要"
  }
  ```

---

### 3.5 代码感知与工具链

#### 3.5.1 内置工具 (Built-in Tools)

Agent 需要内置以下能力。具体工具参数、OpenAI Function Calling schema 与执行接口以 [architecture.md](./architecture.md) 为准。

**文件操作**:

| 工具名 | 功能 |
|--------|------|
| `read_file` | 读取文件内容，支持行范围 |
| `write_file` | 创建新文件或覆盖已有文件 |
| `edit_file` | Search-and-Replace 编辑 |
| `delete_file` | 删除文件 |
| `list_directory` | 列出目录内容 |
| `search_files` | 在文件中搜索文本 |

**Shell 执行**:

| 工具名 | 功能 |
|--------|------|
| `run_command` | 执行 Shell 命令 |

**代码分析**:

| 工具名 | 功能 |
|--------|------|
| `code_symbols` | 提取文件/目录的代码符号 |
| `project_structure` | 生成项目目录树 |

**网络访问**:

| 工具名 | 功能 |
|--------|------|
| `web_fetch` | 获取 URL 内容并转换为可读文本 |
| `web_search` | 网络搜索 |

**上下文管理**:

| 工具名 | 功能 |
|--------|------|
| `compact` | 手动触发上下文压缩 |
| `memory_write` | 写入长期记忆 |
| `memory_search` | 搜索长期记忆 |

#### 3.5.2 代码编辑策略 (Search-and-Replace)

`edit_file` 工具使用 Search-and-Replace 模式：

- **精确匹配**: `old_content` 必须是文件中的**精确子串**（包括缩进空白）
- **唯一性校验**: 如果 `old_content` 在文件中出现多次，返回错误并要求提供更多上下文以唯一定位
- **Diff 预览**: 执行替换前先生成 Diff 预览展示给用户
- **回退支持**: 每次编辑自动创建备份，支持 undo

#### 3.5.3 全局代码感知

- **项目结构分析**: 基于目录遍历 + `.gitignore` 过滤生成项目树
- **符号提取**: 使用 Python `ast` 模块（Python 项目）或 `ctags`（通用）提取代码符号
- **符号地图缓存**: 首次分析后缓存符号地图，文件变更时增量更新

#### 3.5.4 Linter 预检

- **语法检查**: 代码写入文件后，自动运行对应语言的 linter
- **错误反馈**: linter 报错自动注入上下文，Agent 自行修复
- **支持的 linter**: Python (ruff/flake8)、JavaScript/TypeScript (eslint)、可扩展

---

### 3.6 MCP 协议支持

#### 3.6.1 传输方式

支持以下三种 MCP 传输协议：

| 传输方式 | 适用场景 | 实现方式 |
|----------|----------|----------|
| **stdio** | 本地 MCP Server | 通过 `subprocess` 启动，stdin/stdout 通信 |
| **SSE** | 远程 HTTP SSE 服务 | HTTP 长连接 + Server-Sent Events |
| **Streamable HTTP** | MCP 最新协议 | 标准 HTTP 请求/响应 + 可选流式 |

#### 3.6.2 MCP 客户端功能

- **Server 生命周期管理**: 自动启动/停止/重启 MCP Server 进程
- **工具发现**: 连接 Server 后自动获取可用工具列表并注册到 Agent
- **工具调用**: 将 MCP 工具无缝映射到 OpenAI Function Calling 格式
- **超时与重试**: MCP 调用超时自动重试，Server 崩溃自动重启
- **懒加载**: 支持按需加载 MCP Server（首次调用时才启动）

#### 3.6.3 MCP 配置

配置文件 `~/.codecli/mcp.json` 或项目级 `.codecli/mcp.json`：

```json
{
  "mcpServers": {
    "filesystem": {
      "command": "npx",
      "args": ["-y", "@modelcontextprotocol/server-filesystem", "/path"],
      "transport": "stdio"
    },
    "remote-db": {
      "url": "https://mcp.example.com/sse",
      "transport": "sse",
      "headers": {
        "Authorization": "Bearer ${MCP_TOKEN}"
      }
    }
  }
}
```

---

### 3.7 配置系统

#### 3.7.1 配置层级（优先级从高到低）

1. **命令行参数**: `codecli --model gpt-4o --max-tokens 8000`
2. **环境变量**: `CODECLI_MODEL=gpt-4o`
3. **项目级配置**: `.codecli/config.json`（当前工作目录）
4. **全局配置**: `~/.codecli/config.json`
5. **默认值**: 内置默认配置

#### 3.7.2 核心配置项

系统配置包含模型配置、Agent 行为控制、安全策略、UI 偏好及记忆路径设置。
> **详见**: 完整的 `AppConfig` 数据结构定义及字段说明，请参考 [architecture.md](./architecture.md) 的 4.2 节。

#### 3.7.3 System Prompt 自定义

- **项目级规则文件**: `.codeclirules`（类似 `.cursorrules`、`CLAUDE.md`）
  - 放置在项目根目录
  - Agent 启动时自动读取并注入 System Prompt
  - 内容为自然语言的项目规范和编码指令
- **全局规则文件**: `~/.codeclirules`
  - 跨项目的通用规则

---

### 3.8 成本与用量监控

#### 3.8.1 实时 Token 统计

- **每轮显示**: 每次 LLM 调用后显示 `Input Tokens / Output Tokens / Total`
- **累计统计**: 会话内累计 Token 消耗实时更新
- **压缩前后对比**: 触发 compact 时显示压缩前后的 Token 数变化

#### 3.8.2 费用估算

- **模型定价表**: 内置常见模型的定价信息（可配置更新）
- **实时费用**: 每轮调用后显示预估费用
- **会话总费用**: 会话结束时报告总费用
- **每日/每月统计**: 支持 `/cost` 命令查看历史费用统计

#### 3.8.3 预算告警

- **Token 预算**: 单会话 Token 上限（默认 200k），达到 80% 时警告，100% 时熔断
- **费用预算**: 可设置单会话费用上限

---

## 4. 非功能需求

### 4.1 性能

- LLM API 首 Token 延迟由 Provider 决定，框架层增加的延迟 < 50ms
- 工具执行响应时间 < 100ms（文件操作）
- 上下文压缩（microcompact）< 10ms
- 启动时间 < 2s（不含 MCP Server 启动）

### 4.2 可靠性

- Agent Loop 崩溃时自动保存当前会话状态
- MCP Server 崩溃自动重启
- 网络断连自动重试（指数退避）

### 4.3 可扩展性

- 工具注册采用插件化设计，添加新工具只需实现标准接口
- MCP 服务器即插即用
- 配置系统支持动态扩展

### 4.4 兼容性

- 支持 Windows、macOS、Linux
- 支持主流终端模拟器（Terminal.app、iTerm2、Windows Terminal、Alacritty 等）
- Python 3.11+ 运行环境

---

## 5. CLI 接口设计

### 5.1 基础命令

```bash
# 启动交互式会话
codecli

# 启动并指定工作目录
codecli --cwd /path/to/project

# 直接执行单次任务（非交互模式）
codecli -m "为 utils.py 添加单元测试"

# 恢复历史会话
codecli --resume <session_id>
codecli --resume-last

# 使用指定模型
codecli --model deepseek-chat

# 使用指定配置
codecli --config /path/to/config.json
```

### 5.2 会话内斜杠命令

| 命令 | 功能 |
|------|------|
| `/help` | 显示帮助信息 |
| `/compact` | 手动触发上下文压缩 |
| `/clear` | 清空当前会话 |
| `/config` | 查看/修改运行时配置 |
| `/cost` | 查看当前会话的 Token 和费用统计 |
| `/sessions` | 查看历史会话列表 |
| `/model <name>` | 切换模型 |
| `/memory` | 查看/管理长期记忆 |
| `/tools` | 查看当前注册的工具列表 |
| `/mcp` | 查看 MCP Server 状态 |
| `/undo` | 撤销上一次文件操作 |
| `/exit` | 退出会话 |

---

## 6. 实现约束引用

> **目录结构**: 请参考 [tech.md](./tech.md) 的第 7 节获取完整的源代码结构说明。
> **依赖清单**: 请参考 [tech.md](./tech.md) 的第 3 节获取全部依赖库及版本选型要求。
> **接口契约**: 请参考 [architecture.md](./architecture.md) 获取组件职责、状态机、消息格式和运行时数据流。

---

## 7. 未来版本规划 (v2.0+)

以下功能在 MVP 中**不实现**，记录供未来参考：

### 7.1 多智能体协作 (v2.0)

| 协作模式 | 触发场景 | 交互机制 | 核心职责 |
|----------|----------|----------|----------|
| **Subagent (派发)** | 单一明确的子任务 | 主 Agent 唤起，分配目标，等待结果后销毁 | 进程内独立 Agent Loop 实例，异步并发执行 |
| **Teammate (协作)** | 跨端/跨领域的复杂需求 | 平级 Agent 通过消息总线对齐目标 | 各自设定的系统角色下贡献专业代码或审查 |

- Subagent 实现为进程内多实例（独立的 messages、tools、system prompt）
- 通过消息总线（内存队列）进行 Agent 间通信
- 主 Agent 可读取 Subagent 执行结果并汇总

### 7.2 Skills 系统 (v3.0)

- 动态加载的"提示词 + 脚本资源"包
- 扩充 Agent 的领域专业知识和业务流水线
- 支持从远程仓库安装 Skills

### 7.3 沙箱隔离模式 (v3.0)

- Docker 或轻量级虚拟化
- 为当前工作目录构建隔离环境执行编译/测试/高危脚本

### 7.4 Git Worktree 集成 (v3.0)

- 自动检出纯净的 Worktree 进行实验性修改
- 确保主分支代码安全

---

## 8. 验收标准 (MVP)

- [ ] 用户可通过 `codecli` 命令启动交互式会话
- [ ] Agent 能正确理解用户的编程任务，自主拆解并执行
- [ ] 文件读/写/编辑/删除操作正常工作
- [ ] Shell 命令执行带权限控制
- [ ] 流式输出 LLM 响应
- [ ] Diff 预览并确认代码变更
- [ ] 遇到错误能自动读取报错并尝试修复
- [ ] 上下文压缩在 Token 超限时自动触发
- [ ] 长期记忆（CODECLIMEMORY.md + 向量库）正常工作
- [ ] MCP Server 连接、工具发现、工具调用正常
- [ ] 会话可保存和恢复
- [ ] Token/费用统计准确
- [ ] 配置系统多层级覆盖正常
- [ ] 权限系统安全可靠
- [ ] 跨平台（Windows/macOS/Linux）可运行
