from __future__ import annotations

"""CodeCLI 自定义异常类

定义系统统一的基础异常树，所有特定错误均继承自公共基类。
"""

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

class ConfigurationError(CodeCLIError):
    """配置解析、校验失败或环境变量缺失"""

class LLMCommunicationError(CodeCLIError):
    """与 LLM 的通信失败"""
