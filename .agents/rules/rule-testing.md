# 测试实施准则与红线规范 (rule-testing)

> **目标受众**: 开发 Agent、审阅 Agent
> **适用场景**: 编写代码、执行测试、代码审查
> **强制级别**: 绝对遵守（违反此文件者直接打回返工）

本准则定义了 CodeCLI 项目中的所有自动化测试要求。任何新增功能、Bug 修复和重构都**必须**通过自动化测试证明其正确性。我们**不信任口头保证**，只信任测试用例的绿色通过凭证。

---

## 1. 测试层级与范围

### 1.1 单元测试 (Unit Tests)
- **覆盖对象**: 所有独立的纯函数、工具类（如 `CodeAnalysisTool`, `TokenCounter`）。
- **要求**: 
  - 必须覆盖**正常路径**（Happy Path）和**异常边界**（Edge Cases，如空输入、越界）。
  - 所有涉及文件系统 (`Path`) 和网络 (`httpx`, `AsyncOpenAI`) 的操作，在单元测试中**必须被 Mock**（使用 `pytest-mock` 或猴子补丁），严禁在单元测试中发起真实的外部调用或修改真实文件。
  - **运行命令**: `uv run pytest -m "not integration"`

### 1.2 集成测试 (Integration Tests)
- **覆盖对象**: 组件间的协作交互（例如 `AgentLoop` 与 `ContextManager` 和 `ToolRegistry` 的串联配合）。
- **要求**:
  - 必须使用 `@pytest.mark.integration` 装饰器进行标记。
  - 允许使用真实的临时文件系统（通过 pytest 的 `tmp_path` fixture），但依然**必须 Mock 真实的 LLM 网络请求**（除非明确是 E2E 测试）。
  - **运行命令**: `uv run pytest -m integration`

### 1.3 回归测试 (Regression Tests)
- **触发条件**: 所有的 Bugfix 任务。
- **要求**:
  - 在修改任何实现代码之前，开发 Agent **必须**先写一个重现该 Bug 的失败测试（Red）。
  - 修复逻辑后，该测试必须变为通过（Green）。
  - 未提供防回归测试用例的 Bugfix 任务，审阅 Agent 将直接判定为**不通过**。

---

## 2. 测试驱动开发 (TDD) 强制工作流

开发 Agent 在进行任务项开发时，必须遵循以下标准的 TDD 迭代循环：

1. **写测试 (Red)**：根据 `task-xxx.md` 中的验收标准，先写对应的失败测试用例。
2. **跑测试并记录**：运行 pytest，确认测试按预期报错，提取终端报错日志。
3. **写实现 (Green)**：编写满足测试的最小代码实现。
4. **跑测试并验证**：运行 pytest，确认测试通过，并提取终端成功的日志。
5. **记录物理凭证**：在 `task-xxx.md` 的“实现记录”章节中，**必须**粘贴“测试通过的终端日志输出”（Physical Proof），以向审阅 Agent 证明代码可用。

---

## 3. Mock 纪律红线

- **禁止污染本地环境**：任何测试在运行完毕后，不应在项目真实目录（如根目录或 `tests/` 外）遗留垃圾文件、修改配置文件。
- **强制使用 Fixture**：
  - 测试临时文件：必须使用 pytest 提供的 `tmp_path` 或 `tmpdir`。
  - 测试环境变量：必须使用 `monkeypatch.setenv()`。
  - 第三方服务断言：对 OpenAI 和本地 MCP Server 的交互，必须使用 `mocker.patch` 或 `AsyncMock` 截断调用并验证入参，绝对不能把真实 API Key 塞进测试代码。

---

## 4. 审阅 Agent 的测试审核标准

审阅 Agent 在进入 `reviewing` 状态时，必须对照以下清单检查开发 Agent 的测试产物：

1. **有无凭证？** `task-xxx.md` 中是否贴出了最新的 `pytest` 运行结果日志？
2. **Mock 是否彻底？** 检查测试代码，是否存在向真实互联网发起请求的隐患？
3. **覆盖是否全面？** 验收标准里列出的所有情况，是否都有对应的 `test_xxx` 函数？
4. **边界是否考虑？** 是否有针对参数为空、权限不足、超时抛错等异常流的测试用例？

如果有任何一条不满足，审阅 Agent **必须拦截**，将任务状态打回为 `review_failed_dev`。
