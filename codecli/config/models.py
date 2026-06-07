from __future__ import annotations

"""CodeCLI 配置数据模型定义

本模块使用 Pydantic v2 定义了应用所有的配置数据结构，并提供默认值。
"""

from pydantic import BaseModel, Field

class ModelConfig(BaseModel):
    """LLM 模型配置
    
    用于配置调用语言模型所需的基础参数。
    """
    provider: str = "openai"
    name: str = "gpt-4o"
    api_key: str = ""
    base_url: str = "https://api.openai.com/v1"
    max_tokens: int = 8000
    temperature: float = 0.0
    context_window: int = 128000

class AgentConfig(BaseModel):
    """Agent 运行控制配置
    
    配置 Agent Loop 中的循环检测、Token 预算及熔断阈值。
    """
    max_retries: int = 3
    token_budget: int = 200000
    auto_compact_threshold: float = 0.7
    loop_detection_threshold: int = 5

class SecurityConfig(BaseModel):
    """安全性与权限配置
    
    定义文件路径黑白名单、命令白名单，以及 HITL 拦截的超时时间。
    """
    allowed_paths: list[str] = ["./"]
    blocked_paths: list[str] = ["~/.ssh", "~/.aws", "~/.gnupg"]
    command_whitelist: list[str] = ["git", "ls", "cat", "grep", "find", "echo", "pwd", "which"]
    auto_approve_reads: bool = True
    hitl_timeout_seconds: int = 300

class EmbeddingConfig(BaseModel):
    """向量嵌入模型配置
    
    支持 OpenAI 和本地 Embedding 模型。
    """
    provider: str = "openai"
    model: str = "text-embedding-3-small"
    dimensions: int = 1536

class MemoryConfig(BaseModel):
    """项目记忆系统配置
    
    定义项目热记忆、全局记忆文件的路径以及冷记忆的向量库配置。
    """
    project_memory_file: str = "CODECLIMEMORY.md"
    global_memory_file: str = "~/.codeclimemory.md"
    vector_db_path: str = "~/.codecli/memory/qdrant_data"
    auto_extract_memories: bool = True
    embedding: EmbeddingConfig = Field(default_factory=EmbeddingConfig)

class UIConfig(BaseModel):
    """用户交互界面配置"""
    pass

class MCPConfig(BaseModel):
    """MCP 协议连接配置"""
    pass

class AppConfig(BaseModel):
    """应用顶层配置
    
    包含了模型、Agent、安全、UI、记忆、MCP 等所有子配置模块，作为项目统一配置入口。
    """
    model: ModelConfig = Field(default_factory=ModelConfig)
    agent: AgentConfig = Field(default_factory=AgentConfig)
    security: SecurityConfig = Field(default_factory=SecurityConfig)
    ui: UIConfig = Field(default_factory=UIConfig)
    memory: MemoryConfig = Field(default_factory=MemoryConfig)
    mcp: MCPConfig = Field(default_factory=MCPConfig)
