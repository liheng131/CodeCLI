from __future__ import annotations

import logging
import pytest
from codecli.logger import setup_logging

@pytest.fixture(autouse=True)
def clean_handlers():
    """Ensure logging handlers are cleaned up before and after each test."""
    root_logger = logging.getLogger()
    root_logger.handlers.clear()
    yield
    root_logger.handlers.clear()

def test_setup_logging_no_debug(tmp_path, monkeypatch) -> None:
    """1. Given 调用 setup_logging(debug=False)，When 检查 Root Logger 的 handlers，Then 只存在 RotatingFileHandler。"""
    monkeypatch.setattr("pathlib.Path.home", lambda: tmp_path)
    setup_logging(debug=False)
    
    root_logger = logging.getLogger()
    actual_handlers = [h for h in root_logger.handlers if not type(h).__name__ == "LogCaptureHandler"]
    assert len(actual_handlers) == 1
    handler = actual_handlers[0]
    assert isinstance(handler, logging.handlers.RotatingFileHandler)

def test_setup_logging_with_debug(tmp_path, monkeypatch) -> None:
    """2. Given 调用 setup_logging(debug=True)，When 检查 Root Logger 的 handlers，Then 同时存在 RotatingFileHandler 和 StreamHandler。"""
    monkeypatch.setattr("pathlib.Path.home", lambda: tmp_path)
    setup_logging(debug=True)
    
    root_logger = logging.getLogger()
    actual_handlers = [h for h in root_logger.handlers if not type(h).__name__ == "LogCaptureHandler"]
    assert len(actual_handlers) == 2
    handler_types = [type(h) for h in actual_handlers]
    assert logging.handlers.RotatingFileHandler in handler_types
    assert logging.StreamHandler in handler_types
