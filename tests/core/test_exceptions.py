from __future__ import annotations

import pytest
from codecli.exceptions import (
    CodeCLIError,
    ToolExecutionError,
    PermissionDeniedError,
    TokenBudgetExceededError,
    MCPConnectionError,
    CompactionError,
    ConfigurationError,
)

def test_exceptions_inherit_from_base() -> None:
    """3. Given 一段触发了 ToolExecutionError 的抛出逻辑，When 使用 except CodeCLIError 捕获，Then 异常成功被基类捕获。"""
    try:
        raise ToolExecutionError("test tool execution error")
    except CodeCLIError as e:
        assert str(e) == "test tool execution error"
        assert isinstance(e, CodeCLIError)
        assert isinstance(e, Exception)
    else:
        pytest.fail("Exception was not caught by base class CodeCLIError")

def test_all_exceptions_available() -> None:
    assert issubclass(PermissionDeniedError, CodeCLIError)
    assert issubclass(TokenBudgetExceededError, CodeCLIError)
    assert issubclass(MCPConnectionError, CodeCLIError)
    assert issubclass(CompactionError, CodeCLIError)
    assert issubclass(ConfigurationError, CodeCLIError)
