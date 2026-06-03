# 任务协作流程协议 (Task Collaboration Protocol)

> **本文档是三个 Agent（设计 Agent / 开发 Agent / 审阅 Agent）的共享协作协议，为状态机、流转规则、执行纪律的唯一权威来源。** 其他文档中涉及相同内容时应引用本文档而非重定义。
>
> **适用范围**: 本协议为通用任务协作规约，可适用于任何采用 Spec Coding 方法论的软件项目。

---

## 1. 文档目的

本文档统一说明三类 Agent 在项目开发全生命周期中的协作流程，用于回答以下问题：

- 一个项目如何从"想法"推进到"全部任务完成"
- 三类 Agent 各自负责什么、何时接手、何时交接
- 一个任务项如何从"收到任务"推进到"最终完成"
- 正常情况、返工情况、升级情况如何处理
- `plan.md`、`task-{序号}-{类型}-{名称}.md`、设计方案、实现结果、审阅结论之间如何衔接

---

## 2. 参与角色

| 角色 | 核心职责 | 工作粒度 |
|------|------|------|
| 设计 Agent | 将任务转为可执行技术方案（生成/更新 task 文件），并执行依赖影响分析 | 任务项级 |
| 开发 Agent | 按设计方案实现代码，执行 TDD 并自测 | 任务项级 |
| 审阅 Agent | 依据四大维度审查需求、设计、代码与风险 | 任务项级 |

---

## 3. 依赖文档体系

本协议假设项目遵循 Spec Coding 文档组织架构。以下文档按**加载策略**分类：

| 文档 | 加载策略 | 用途 | 在流程中的角色 |
|------|----------|------|----------------|
| `AGENTS.md` | **强制注入** — 每次会话作为 System Prompt | 行为准则、红线约束 | 决定"怎么写代码" |
| `task-xxx.md` | **局部注入** — 当前任务会话的核心背景 | 当前任务的设计方案与验收标准 | 决定"现在要干什么" |
| `plan.md` | **状态同步** — 仅在任务切换时读取 | 任务列表与依赖关系 | 决定"当前任务是什么、先后顺序如何" |
| `requirements.md` | **按需读取** — 通过工具查阅 | 业务目标、范围、验收基线 | 判断"做得对不对" |
| `architecture.md` | **按需读取** — 通过工具查阅 | 模块边界、分层设计、组件职责 | 判断"方案是否合理" |
| `tech.md` | **按需读取** — 通过工具查阅 | 技术选型、编码规范、工程约定 | 判断"实现是否符合约定" |

> **关键原则**: `requirements.md`、`architecture.md`、`tech.md` 是"参考字典"，在设计阶段由设计 Agent 主动查阅以构建 task 文件，在编码阶段由开发 Agent 按需查阅。**绝对不要全量注入这三份文档。**

---

## 4. 标准任务流转

本节按照状态机的合法流转来描述任务项的协作全生命周期。任务状态记录在对应的 `task-{序号}-{类型}-{名称}.md` 文件中。

### 4.1 正常状态流转（一次通过）

```mermaid
flowchart LR
    backlog --> designing --> design_done --> developing --> develop_done --> reviewing --> done
```

| 状态节点 | 核心动作 | 责任角色 |
|---|---|---|
| `backlog` | 任务在 plan.md 中已列出，但尚未开始。 | - |
| `designing` | 检查需求与上下文，出具具体的技术实现方案。 | 设计 Agent |
| `design_done` | 设计方案完成，task 文件已填写完整，等待开发。 | 设计 Agent |
| `developing` | 基于设计方案，执行 TDD 开发流程并完成自测。 | 开发 Agent |
| `develop_done`| 代码实现与测试均已完成，等待审阅。 | 开发 Agent |
| `reviewing` | 依据四大维度（需求、设计、代码、风险）进行审查。 | 审阅 Agent |
| `done` | 审查通过，任务项完成闭环。 | 审阅 Agent |

### 4.2 异常状态流转（返工与阻塞）

当推进过程中遇到不符合预期的情况时，将偏离主流程进入异常流转分支。

```mermaid
flowchart TD
    reviewing -->|发现设计缺陷/越界| review_failed_design
    reviewing -->|发现代码错误/未遵从设计| review_failed_dev
    
    review_failed_design --> designing
    review_failed_dev --> developing
    
    any((任意进行中状态)) -->|需求模糊/前置依赖缺失| blocked
    blocked -->|向用户澄清/获得输入| resumed((恢复对应状态))
    
    done -->|发现缺陷/重构需求| rolled_back
    rolled_back -->|修复任务 done + 验证通过| done
```

### 异常流转规则：

1. **设计问题返工 (`review_failed_design`)**
   - **流转路径**: `reviewing` -> `review_failed_design` -> `designing` -> `design_done` -> `developing` -> `develop_done` -> `reviewing`
   - **执行逻辑**: 审阅时发现架构不合理或需求覆盖有遗漏，将任务打回给**设计 Agent** 重新修改方案。方案修正后，**开发 Agent** 必须基于新方案重写或修改代码。

2. **开发问题返工 (`review_failed_dev`)**
   - **流转路径**: `reviewing` -> `review_failed_dev` -> `developing` -> `develop_done` -> `reviewing`
   - **执行逻辑**: 设计方案没有问题，但代码实现存在 Bug、未覆盖边界情况或未严格遵守设计方案。此时直接打回给**开发 Agent** 进行修复。

3. **需求问题与阻塞 (`blocked`)**
   - **流转路径**: 遭遇外部障碍 -> `blocked` -> 暂停并向用户提问 -> 获得答复 -> 继续 `designing` 或 `developing`
   - **执行逻辑**: 若需求定义不清或出现不可解决的技术冲突，Agent 无法自行决策，必须通过 `blocked` 状态暂停执行，等待人类用户的明确答复后再恢复工作。

### 5.3 任务回滚流转（Bug 修复 / 重构 / 重写）

当已完成任务（`done`）被发现存在缺陷或需要进行重构/重写时，触发回滚流程。**回滚动作不在原始任务上执行，而是创建新的增量任务，原始任务仅作为"挂起标记"表示当前不可信。**

#### 回滚流转图

```mermaid
flowchart TD
    subgraph 原始任务
        OD["done"] -->|发现缺陷/重构需求| OR["rolled_back"]
        OR -->|修复任务 done + 验证通过| OD2["done"]
    end
    
    subgraph 增量修复任务
        B["backlog"] --> D["designing"] --> DD["design_done"] --> DV["developing"] --> DVD["develop_done"] --> R["reviewing"] --> DN["done"]
    end
```

#### 回滚执行规则

1. **创建增量任务**
   - 在 `plan.md` 中追加新的增量任务条目（类型标记为 `bugfix` 或 `refactor`）
   - 在 `.agents/docs/task/` 目录下创建对应的 task 文件，必须在"影响范围"中列出受影响的原始任务编号
   - 增量任务走完整的 `backlog → designing → ... → done` 标准流程

2. **原始任务标记**
   - 增量任务创建后，影响范围内的所有原始任务状态从 `done` 变更为 `rolled_back`
   - `rolled_back` 表示"原始任务暂时不可信，等待修复验证"
   - 原始任务不重新进入设计/开发流程，其历史记录完整保留

3. **依赖影响分析（设计 Agent 在增量任务 design_done 时执行）**
   - 判定修复是否变更原始任务的接口/契约（函数签名、API 返回结构、DB schema）
   - **接口不变**：下游任务保持 `done`，在增量任务 task 文件的影响分析章节中追加"已验证不受影响"备注
   - **接口变更**：检查 `plan.md` 中原始任务的所有下游依赖链，列出受影响任务列表

4. **级联回滚规则（仅接口变更时触发）**
   - 设计 Agent 列出受影响的下游任务后，**暂停执行**
   - 在增量任务 task 文件的"影响分析"章节输出影响分析报告，等待用户确认
   - 用户确认后，受影响任务 `done → rolled_back`
   - 修复顺序：按依赖链从上到下（先修上游，再修下游）
   - **重要**：增量任务的设计方案需要在"下游适配方案"章节中覆盖所有级联适配内容

5. **恢复条件**
   - 增量修复任务审阅通过（`done`）
   - 原始任务的验收标准经再次验证仍满足
   - 受影响的下游任务（若级联回滚）逐个验证通过
   - 满足以上条件后，各 `rolled_back` 任务恢复为 `done`
   - **验证不通过**：自动为该任务创建新的增量修复任务

6. **接口变更判定标准**
   - 函数/方法签名变更（参数增删、返回值类型变更）
   - API 端点路径、请求体/响应体结构变更
   - 数据库 schema 变更（表结构、字段类型、约束变更）
   - 不满足以上条件但可能导致下游行为异常的数据语义变更，也视为接口变更
   - 仅内部实现逻辑变更、不改变输入输出约定的，不属于接口变更

#### 回滚场景分类

**场景一：Bug 修复（接口不变）**

```text
原始任务: done → rolled_back → (修复任务 done) → done
修复任务: backlog → designing → design_done → developing → develop_done → reviewing → done
```

设计方案必填项：缺陷表现、复现步骤、根因分析。  
审阅核心关注：是否修复根因、是否引入回归。

**场景二：重构/重写（接口不变）**

```text
原始任务: done → rolled_back → (修复任务 done) → done
修复任务: backlog → designing → design_done → developing → develop_done → reviewing → done
```

设计方案必填项：重构动机、重构前后对比、兼容性说明。  
审阅核心关注：行为是否保持不变、接口兼容性。  
TDD 物理凭证必须包含行为不变的对比测试 + 回归测试。

若重构同时改变了外部行为（如修改 API 响应字段名），该改变属于接口变更，触发场景三的级联机制，但任务类型仍标记为 `refactor`。

**场景三：Bug 修复 / 重构导致接口变更（级联回滚）**

```text
原始任务: done → rolled_back → (等待确认) → rolled_back → (修复验证) → done
受影响下游任务: done → (等待确认) → rolled_back → (逐个验证) → done
修复任务: backlog → designing → design_done → (暂停确认) → developing → develop_done → reviewing → done
```

级联回滚只发生在接口/契约变更时。内部实现修复不触发级联。  
设计 Agent 在 design_done 时完成影响分析并暂停，等待用户确认后再继续。

**场景四：新增功能（无回滚）**

```text
backlog → designing → design_done → developing → develop_done → reviewing → done
```

与标准主流程一致，任务类型标记为 `feature`。不触发任何已有任务的 `rolled_back`。若新增功能需要修改已有代码，受影响任务按场景一或场景三处理。

---

## 6. 各阶段详细规则

### 6.1 设计阶段

#### 6.1.1 进入条件

- 前依赖任务已经全部done，且当前任务项尚无可执行技术方案（task 文件中"设计方案"为空）
- 或审阅结论判定为"设计问题"（`review_failed_design`）

#### 6.1.2 输入

- `plan.md`（确认任务边界与依赖）
- `requirements.md`（按需查阅相关章节）
- `architecture.md`（按需查阅相关章节）
- `tech.md`（按需查阅相关章节）
- 审阅反馈（返工场景，记录在 task 文件的"审阅记录"中）

#### 6.1.3 输出

- 完整填写 task 文件的以下章节：
  - §1 任务目标
  - §2 约束边界
  - §3 设计方案（架构定位、组件分解、数据流、接口定义、错误处理、边界情况）
  - §4 验收标准
  - §5 测试策略
- 将 task 文件状态更新为 `design_done`

#### 6.1.4 设计阶段规则

- 设计始终按**任务项级**进行。
- 设计必须显式覆盖：架构定位、组件分解、数据流、接口定义、错误处理、边界情况、测试策略。
- 接口和输入输出必须足够具体，开发 Agent 无需二次猜测。
- 设计不得引入 `requirements.md`、`architecture.md`、`tech.md` 中未定义的新技术栈或新架构模式。
- 返工时，只允许修改当前任务项的方案，不得借返工之名重写其他任务的方案。

#### 6.1.5 设计完成判定

- 任务项验收标准均有映射实现路径
- 不违反 `requirements.md`、`architecture.md`、`tech.md`
- 接口和输入输出足够具体，开发无需二次猜测
- task 文件状态已更新为 `design_done`

---

### 6.2 开发阶段

#### 6.2.1 进入条件

- 当前 task 文件状态为 `design_done`，已存在可执行设计方案
- 或审阅结论判定为"开发问题"（`review_failed_dev`）

#### 6.2.2 输入

- `AGENTS.md`（强制注入）
- 当前 task 文件（局部注入，作为核心背景）
- `architecture.md`、`tech.md`（仅遇到接口不确定时按需查阅）
- 审阅反馈（返工场景，记录在 task 文件的"审阅记录"中）

#### 6.2.3 输出

- 代码实现
- 测试实现与执行结果
- 更新 task 文件的"实现记录"章节（需包含精确改动锚点与 TDD 物理凭证）
- 将 task 文件状态更新为 `develop_done`

#### 6.2.4 开发阶段规则

- 只处理当前任务项，不主动扩展到其他任务或模块。
- 必须遵循 TDD：
  - Red：先写失败测试
  - Green：写最小实现
  - Refactor：在测试通过后整理结构
- 实现必须严格遵循已批准设计，不得擅自偏离。
- 每次重要进展后应更新 task 文件的"实现记录"章节，并提供精确的**改动范围锚点**（类名/函数名/行号）与测试通过的**终端日志物理凭证**。

#### 6.2.5 开发完成判定

- 测试通过
- 当前任务项验收标准已覆盖
- 关键边界情况已处理
- task 文件"实现记录"已完整填写，状态已更新为 `develop_done`

---

### 6.3 审阅阶段

#### 6.3.1 进入条件

- 当前 task 文件状态为 `develop_done`
- 开发 Agent 已完成当前任务项实现

#### 6.3.2 输入

- 当前 task 文件（完整内容：设计方案 + 实现记录）
- `requirements.md`（按需查阅）
- `architecture.md`（按需查阅）
- `tech.md`（按需查阅）
- 当前实现产物（代码与测试）

#### 6.3.3 输出

- 审阅结论：通过 / 不通过
- 更新 task 文件的"审阅记录"章节：
  - 通过：记录审阅通过，状态更新为 `done`
  - 不通过：输出精确的**结构化缺陷报告**（文件 -> 定位 -> 缺陷 -> 期望结果），标注失败类型（`review_failed_design` 或 `review_failed_dev`），递增返工次数

#### 6.3.4 审阅四大维度

1. 需求合规性  
   对照 task 文件"验收标准"与 `requirements.md`，检查所有验收标准是否满足。

2. 设计与架构合规性  
   对照 task 文件"设计方案"与 `architecture.md`，检查实现是否越界、违背模块边界或错误使用流程。

3. 代码质量  
   对照 `tech.md`，检查可读性、可维护性、错误处理、日志、结构与命名。

4. 风险评估  
   检查是否引入安全、性能、回归、部署、迁移或数据风险。

#### 6.3.5 审阅完成判定

- 四个维度无阻塞问题则通过
- 有阻塞问题则不通过，并明确分类（设计问题 / 开发问题）

---

## 7. 异常与返工流程

### 7.1 失败类型定义

| 类型 | 含义 | 下一步 |
|------|------|------|
| 设计问题 | 方案本身不成立、不完整、与架构冲突 | 回到设计 Agent |
| 开发问题 | 实现错误、不完整、未按方案执行 | 回到开发 Agent |
| 需求问题 | 需求模糊、冲突、不可验证 | 暂停并澄清需求 |

### 7.2 返工分支

#### 7.2.1 设计问题返工

流程为：`设计微调 -> 开发重做 -> 审阅复查`

规则：
- 只允许修改失败任务项的方案
- 必须在 task 文件"审阅记录"中记录"因何失败、如何修正"
- 不允许借返工之名重写其他任务的方案

#### 7.2.2 开发问题返工

流程为：`开发返工 -> 审阅复查`

规则：
- 开发 Agent 必须针对审阅 Agent 的问题逐条修复
- 不允许只修表象、不修根因
- 必须在 task 文件"实现记录"中补充"修了什么、为何修"

#### 7.2.3 需求问题处理

流程为：`暂停执行 -> 向用户澄清 -> 视情况回设计或回开发`

规则：
- 未澄清前不得继续推进
- 如澄清影响设计边界，应先回设计阶段
- 如澄清只影响实现细节，可直接回开发阶段

#### 7.2.4 交叉问题处理

若审阅同时发现设计问题与开发问题：

1. 先处理设计问题
2. 再重新开发
3. 最后重新审阅

不得跳过设计修正直接改代码。

---

## 8. 升级与终止条件

### 8.1 必须暂停并澄清的情况

- 当前任务项身份不明确
- `plan.md` 与实际任务描述不一致
- 验收标准模糊或不可测试
- 设计方案与 `tech.md` / `architecture.md` 冲突
- 开发说明不足以判断实现内容
- 基础文档缺失或不可读

### 8.2 必须升级给用户的情况

- 单个任务项返工达到 5 次
- 证明在现有 `requirements.md` / `architecture.md` / `tech.md` 约束下无法完成任务
- 任务范围明显超出当前 `plan.md`
- 设计返工需要改变模块级边界，而不仅是任务项微调

---

## 9. 状态机定义

### 9.1 推荐状态

| 状态 | 说明 |
|------|------|
| `backlog` | 未开始 |
| `designing` | 设计中 |
| `design_done` | 设计完成，待开发 |
| `developing` | 开发中 |
| `develop_done` | 开发完成，待审阅 |
| `reviewing` | 审阅中 |
| `review_failed_design` | 审阅失败，设计问题 |
| `review_failed_dev` | 审阅失败，开发问题 |
| `blocked` | 阻塞中 |
| `done` | 已完成 |
| `rolled_back` | 已完成但因缺陷/重构需求回滚，等待修复验证 |

### 9.2 合法流转

```text
backlog -> designing -> design_done -> developing -> develop_done -> reviewing -> done

reviewing -> review_failed_design -> designing -> design_done -> developing -> develop_done  -> reviewing

reviewing -> review_failed_dev -> developing -> develop_done  -> reviewing

任意进行中状态 -> blocked
blocked -> designing / developing / reviewing

done -> rolled_back
rolled_back -> done
```

---

## 10. Task 文件规范

### 10.1 文件命名

```text
.agents/docs/task/task-{三位序号}-{类型}-{名称}.md
```

- **序号**：三位数字，零填充（001, 002, ...）
- **类型**：`feature` | `bugfix` | `refactor`
- **名称**：简短的任务描述，使用连字符分隔

示例：
- `task-001-feature-项目初始化.md`
- `task-025-bugfix-配置加载空指针.md`
- `task-026-refactor-重构权限模块.md`

### 10.2 文件结构

每个 task 文件必须包含以下章节（详见 `task_template.md`）：

1. **元数据**：类型、状态、依赖、影响范围、返工次数、时间戳
2. **任务目标**：从 plan.md 提取的任务意图
3. **约束边界**：架构/技术/需求约束 + 排除范围
4. **设计方案**：设计 Agent 产出的技术实现方案
5. **验收标准**：具体可测试的条件清单
6. **测试策略**：TDD 测试用例设计
7. **实现记录**：开发 Agent 的改动锚点与 TDD 凭证
8. **审阅记录**：审阅 Agent 的结论与缺陷报告
9. **影响分析**（仅 bugfix/refactor）：接口变更判定与级联分析

### 10.3 状态即事实

- 每个 task 文件中的"状态"字段是该任务当前状态的**唯一事实来源**
- `plan.md` 不记录状态，只记录任务列表和依赖关系
- 要了解项目整体进度，需扫描 `.agents/docs/task/` 目录下所有 task 文件的"状态"字段

---

## 11. 典型场景示例

### 11.1 从 0 到 1 完整流程

```text
Bootstrap: 想法 → requirements.md → tech.md → architecture.md → plan.md → AGENTS.md
任务迭代: 
  task-001: backlog → designing → design_done → developing → develop_done → reviewing → done
  task-002: backlog → designing → design_done → developing → develop_done → reviewing → done
  ...
  task-040: ... → done
项目完成。
```

### 11.2 首次成功通过

```text
状态流转: backlog -> designing -> design_done -> developing -> develop_done -> reviewing -> done
执行说明: 设计 Agent 产出方案(task文件) -> 开发 Agent 完成实现与测试 -> 审阅 Agent 通过 -> 完成
```

### 11.3 因设计问题返工一次

```text
状态流转: backlog -> designing -> design_done -> developing -> develop_done -> reviewing -> review_failed_design -> designing -> design_done -> developing -> develop_done -> reviewing -> done
执行说明: 设计出方案 -> 开发实现 -> 审阅发现方案边界有误 -> 驳回设计微调方案 -> 开发重新实现 -> 审阅通过 -> 完成
```

### 11.4 因开发问题返工一次

```text
状态流转: backlog -> designing -> design_done -> developing -> develop_done -> reviewing -> review_failed_dev -> developing -> develop_done -> reviewing -> done
执行说明: 已有设计 -> 开发实现 -> 审阅发现异常处理不完整 -> 驳回开发修复 -> 审阅通过 -> 完成
```

### 11.5 因需求不清暂停

```text
状态流转: backlog -> designing (或 reviewing 等) -> blocked -> designing (或 developing 等)
执行说明: 设计/审阅阶段发现需求不明确 -> 标记阻塞并暂停 -> 向用户澄清 -> 澄清后恢复相应状态继续
```

### 11.6 Bug 修复（接口不变）

```text
原始任务: done -> rolled_back -> done
修复任务: backlog -> designing -> design_done -> developing -> develop_done -> reviewing -> done
执行说明: 发现缺陷 -> 创建 bugfix 增量任务 -> 原始任务标记 rolled_back -> 修复任务走完整标准流程 ->
          审阅通过 -> 验证原始任务验收标准仍满足 -> 原始任务恢复 done
```

### 11.7 重构/重写（接口不变）

```text
原始任务: done -> rolled_back -> done
修复任务: backlog -> designing -> design_done -> developing -> develop_done -> reviewing -> done
执行说明: 重构需求 -> 创建 refactor 增量任务 -> 原始任务标记 rolled_back -> 修复任务走完整标准流程 ->
          审阅通过 -> 验证行为不变 -> 原始任务恢复 done
```

### 11.8 重构导致接口变更（级联回滚）

```text
原始任务: done -> rolled_back -> (暂停确认) -> rolled_back -> done
受影响下游任务: done -> (暂停确认) -> rolled_back -> done
修复任务: backlog -> designing -> design_done -> (暂停确认) -> developing -> develop_done -> reviewing -> done
执行说明: 重构任务创建 -> 原始任务 done -> rolled_back -> 设计 Agent 分析依赖链 ->
          发现接口变更影响下游 -> 暂停，列出受影响任务让用户确认 -> 用户确认后下游也 rolled_back ->
          修复任务开发 -> 审阅通过 -> 按依赖顺序逐个验证 -> 全部恢复 done
```

### 11.9 新增功能

```text
状态流转: backlog -> designing -> design_done -> developing -> develop_done -> reviewing -> done
执行说明: 与标准主流程一致。任务类型标记为 feature。不触发已有任务的 rolled_back。
```

### 11.10 重构已有项目

```text
Discovery: 逆向盘点 → 补充 architecture.md / tech.md → 确认 requirements.md → AGENTS.md 补充红线
规划: 制定 plan.md（切片替换计划）
任务迭代:
  task-001-refactor-重构模块A: backlog → ... → done
  task-002-refactor-重构模块B: backlog → ... → done
  task-003-feature-新增功能X: backlog → ... → done
项目完成。
```

---

## 12. 执行纪律

- **严禁凭空捏造任务 (白名单制)**: `plan.md` 是任务列表的权威来源。任何 Agent 绝对禁止生成、扩展、臆想或执行其中未列出的任务。首次启动时由设计 Agent 解析 `plan.md` 后创建各 task 文件。
- **严格串行依赖拦截**: 任何任务开始前，必须核对 task 文件中的"依赖"列。若存在依赖项且该依赖项对应的 task 文件状态非 `done`，则该任务立即进入 `blocked`，严禁跨级跳步执行。
- 不得跳过设计直接开发未定义任务
- 不得跳过审阅直接标记完成
- 不得把设计问题伪装成开发问题处理
- 不得在返工时擅自扩大范围
- 所有状态流转必须可在 task 文件中追踪
