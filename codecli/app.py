from __future__ import annotations

"""CodeCLI 应用组合根

作为整个应用的入口，负责统一实例化并按照架构层次组装所有内部组件。
"""

import logging
from unittest.mock import MagicMock

from codecli.config.models import AppConfig

logger = logging.getLogger(__name__)

class Application:
    """应用组合根 (Composition Root)
    
    用于初始化和管理 CodeCLI 的生命周期以及内部五大核心层组件。
    目前部分组件使用 Mock 占位以打通依赖注入。
    """
    
    def __init__(self, config: AppConfig):
        """初始化 Application 实例。
        
        Args:
            config: 应用全局配置对象。
        """
        self.config = config
        
        # Layer 5: 持久化层
        self.session_store = MagicMock()
        self.cost_tracker = MagicMock()
        self.vector_store = MagicMock()

        # Layer 4: 能力供应层
        self.embedding_provider = MagicMock()
        self.tool_registry = MagicMock()
        self.mcp_manager = MagicMock()

        # Layer 3: 上下文管理层
        self.token_counter = MagicMock()
        self.memory_manager = MagicMock()
        self.compaction = MagicMock()
        self.context_manager = MagicMock()
        self.prompt_builder = MagicMock()

        # Layer 2: 中枢控制层
        self.llm_client = MagicMock()
        self.permission_manager = MagicMock()
        self.agent_loop = MagicMock()

        # Layer 1: 交互层
        self.console = MagicMock()
        self.renderer = MagicMock()
        self.streaming_display = MagicMock()
        self.input_handler = MagicMock()

        logger.info("Application initialized with dummy components")

    async def run(self) -> None:
        """启动应用主循环。
        
        持续监听用户输入，交由 Agent Loop 进行任务规划与执行。
        """
        logger.info("Application run loop started")
