from __future__ import annotations

import logging
from unittest.mock import MagicMock

from codecli.config.models import AppConfig
from codecli.app import Application

def test_application_initialization() -> None:
    """4. Given Application 实例化，When 传入有效的 AppConfig，Then 对象内部成功挂载各大 Layer 的属性且运行不崩溃。"""
    config = AppConfig()
    
    app = Application(config)
    
    assert app.config is config
    assert isinstance(app.session_store, MagicMock)
    assert isinstance(app.cost_tracker, MagicMock)
    assert isinstance(app.vector_store, MagicMock)
    assert isinstance(app.embedding_provider, MagicMock)
    assert isinstance(app.tool_registry, MagicMock)
    assert isinstance(app.mcp_manager, MagicMock)
    assert isinstance(app.token_counter, MagicMock)
    assert isinstance(app.memory_manager, MagicMock)
    assert isinstance(app.compaction, MagicMock)
    assert isinstance(app.context_manager, MagicMock)
    assert isinstance(app.prompt_builder, MagicMock)
    assert isinstance(app.llm_client, MagicMock)
    assert isinstance(app.permission_manager, MagicMock)
    assert isinstance(app.agent_loop, MagicMock)
    assert isinstance(app.console, MagicMock)
    assert isinstance(app.renderer, MagicMock)
    assert isinstance(app.streaming_display, MagicMock)
    assert isinstance(app.input_handler, MagicMock)
