from __future__ import annotations

import os
import json
from pathlib import Path

import pytest
from pytest_mock import MockerFixture

from codecli.config.loader import ConfigLoader
from codecli.config.models import AppConfig
from codecli.exceptions import ConfigurationError

def test_load_empty_configs_returns_defaults(tmp_path: Path) -> None:
    """1. Given 多个空 JSON 和空环境，When 调用 load()，Then 返回包含默认值的 AppConfig"""
    global_path = tmp_path / "global.json"
    project_path = tmp_path / "project.json"
    
    loader = ConfigLoader(global_path, project_path)
    config = loader.load([])
    
    assert isinstance(config, AppConfig)
    assert config.model.name == "gpt-4o"
    assert config.model.provider == "openai"
    assert config.agent.max_retries == 3

def test_load_merge_priority(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """2. Given 全局 JSON、项目 JSON、环境变量和 CLI 参数都有提供，When 调用合并逻辑，Then 最终字典的值匹配 CLI 参数（最高优先级）"""
    global_path = tmp_path / "global.json"
    global_path.write_text(json.dumps({"model": {"name": "global-model", "temperature": 0.5}}))
    
    project_path = tmp_path / "project.json"
    project_path.write_text(json.dumps({"model": {"name": "project-model", "max_tokens": 1000}}))
    
    monkeypatch.setenv("CODECLI_MODEL_NAME", "env-model")
    monkeypatch.setenv("CODECLI_AGENT_MAX_RETRIES", "5")
    
    loader = ConfigLoader(global_path, project_path)
    config = loader.load(["--model-name", "cli-model", "--model-temperature", "0.8"])
    
    assert config.model.name == "cli-model"
    assert config.model.temperature == 0.8
    assert config.model.max_tokens == 1000
    assert config.agent.max_retries == 5

def test_resolve_env_references(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """3. Given 一个包含 ${MY_API_KEY} 的 JSON 字符串，When 调用解析，Then 正确替换为系统环境变量的值"""
    global_path = tmp_path / "global.json"
    global_path.write_text(json.dumps({"model": {"api_key": "${MY_API_KEY}"}}))
    project_path = tmp_path / "project.json"
    
    monkeypatch.setenv("MY_API_KEY", "secret-key")
    
    loader = ConfigLoader(global_path, project_path)
    config = loader.load([])
    
    assert config.model.api_key == "secret-key"

def test_resolve_env_references_with_fallback(tmp_path: Path) -> None:
    """4. Given 包含 ${UNKNOWN_VAR:fallback} 的配置，When 解析，Then 替换为 fallback"""
    global_path = tmp_path / "global.json"
    global_path.write_text(json.dumps({"model": {"api_key": "${UNKNOWN_VAR:fallback-key}"}}))
    project_path = tmp_path / "project.json"
    
    loader = ConfigLoader(global_path, project_path)
    config = loader.load([])
    
    assert config.model.api_key == "fallback-key"

def test_resolve_env_references_missing_throws(tmp_path: Path) -> None:
    """5. Given 包含 ${MISSING_VAR} 且未提供环境变量，When 解析，Then 抛出 ConfigurationError 异常"""
    global_path = tmp_path / "global.json"
    global_path.write_text(json.dumps({"model": {"api_key": "${MISSING_VAR}"}}))
    project_path = tmp_path / "project.json"
    
    loader = ConfigLoader(global_path, project_path)
    
    with pytest.raises(ConfigurationError):
        loader.load([])
