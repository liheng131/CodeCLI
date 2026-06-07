from __future__ import annotations

"""CodeCLI 配置加载器

负责解析、合并并实例化 CodeCLI 的多层级配置。支持默认值、JSON 文件、
环境变量和命令行参数的逐层覆盖合并，并解析环境变量引用。
"""

import argparse
import json
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from codecli.config.models import AppConfig
from codecli.exceptions import ConfigurationError

class ConfigLoader:
    """配置加载器类
    
    负责按照特定的优先级顺序加载配置：默认值 -> 全局 JSON -> 项目 JSON -> 环境变量 -> 命令行参数。
    同时，它能够处理配置文件中的 `${VAR:default}` 等环境变量占位符。
    """
    def __init__(self, global_config_path: Path, project_config_path: Path):
        """初始化配置加载器
        
        Args:
            global_config_path: 全局配置 JSON 文件的路径。
            project_config_path: 项目级配置 JSON 文件的路径。
        """
        self.global_config_path = global_config_path
        self.project_config_path = project_config_path

    def load(self, argv: Optional[List[str]] = None) -> AppConfig:
        """执行加载流程并返回校验后的配置模型。
        
        Args:
            argv: 可选的命令行参数列表，通常是 sys.argv[1:]。
            
        Returns:
            完全合并且通过 Pydantic 校验的顶层 AppConfig 实例。
            
        Raises:
            ConfigurationError: 如果 JSON 解析失败，或引用的环境变量不存在且无默认值。
            pydantic.ValidationError: 当配置数据无法转换为给定的 Schema 时抛出。
        """
        config_dict: dict[str, Any] = {}

        # 1. Global JSON
        global_dict = self._load_json_as_dict(self.global_config_path)
        config_dict = self._deep_merge(config_dict, global_dict)

        # 2. Project JSON
        project_dict = self._load_json_as_dict(self.project_config_path)
        config_dict = self._deep_merge(config_dict, project_dict)

        # 3. Environment variables
        env_dict = self._parse_env_vars()
        config_dict = self._deep_merge(config_dict, env_dict)

        # 4. CLI arguments
        if argv is not None:
            cli_dict = self._parse_cli_args(argv)
            config_dict = self._deep_merge(config_dict, cli_dict)

        # 5. Resolve env references
        resolved_dict = self._resolve_env_references(config_dict)

        return AppConfig.model_validate(resolved_dict)

    def _load_json_as_dict(self, path: Path) -> dict[str, Any]:
        """读取指定路径的 JSON 文件内容。
        
        Args:
            path: 指向 JSON 文件的 pathlib.Path 实例。
            
        Returns:
            解析后的 JSON 字典。若文件不存在或为空，则返回空字典。
            
        Raises:
            ConfigurationError: 文件存在但内容不是有效的 JSON 格式时抛出。
        """
        if not path.exists():
            return {}
        try:
            content = path.read_text(encoding="utf-8").strip()
            if not content:
                return {}
            return json.loads(content)
        except json.JSONDecodeError as e:
            raise ConfigurationError(f"Invalid JSON in {path}: {e}")

    def _parse_env_vars(self) -> dict[str, Any]:
        """解析系统环境变量中的 CODECLI_ 前缀变量。
        
        Returns:
            将环境变量解析后映射生成的嵌套字典，用于与已有配置合并。
        """
        result: dict[str, Any] = {}
        for key, value in os.environ.items():
            if key.startswith("CODECLI_"):
                parts = key[len("CODECLI_"):].lower().split("_")
                if not parts:
                    continue
                    
                top_level = parts[0]
                if top_level in ["model", "agent", "security", "memory", "ui", "mcp"]:
                    field_name = "_".join(parts[1:])
                    if top_level not in result:
                        result[top_level] = {}
                    result[top_level][field_name] = value
        return result

    def _parse_cli_args(self, argv: List[str]) -> dict[str, Any]:
        """手动解析命令行参数覆盖。
        
        例如，将 --model-name gpt-4 或 --model gpt-4 转换为对应的配置嵌套字典。
        
        Args:
            argv: 命令行参数列表。
            
        Returns:
            参数解析后生成的配置更新字典。
        """
        result: dict[str, Any] = {}
        i = 0
        while i < len(argv):
            arg = argv[i]
            if arg.startswith("--"):
                key = arg[2:] 
                # Special case for --model
                if key == "model" and i + 1 < len(argv) and not argv[i+1].startswith("--"):
                    if "model" not in result:
                        result["model"] = {}
                    result["model"]["name"] = argv[i+1]
                    i += 2
                    continue
                    
                parts = key.split("-", 1) 
                if len(parts) == 2:
                    top_level = parts[0].replace("-", "_")
                    field_name = parts[1].replace("-", "_")
                    if i + 1 < len(argv) and not argv[i+1].startswith("--"):
                        value = argv[i+1]
                        i += 2
                    else:
                        value = "True"
                        i += 1
                        
                    if top_level not in result:
                        result[top_level] = {}
                    result[top_level][field_name] = value
                else:
                    i += 1
            else:
                i += 1
        return result

    def _deep_merge(self, base: dict[str, Any], update: dict[str, Any]) -> dict[str, Any]:
        """递归合并两个嵌套字典。
        
        Args:
            base: 基础配置字典。
            update: 需要合并进去的增量配置字典。
            
        Returns:
            合并后在 base 上就地修改的字典。
        """
        for k, v in update.items():
            if k in base and isinstance(base[k], dict) and isinstance(v, dict):
                base[k] = self._deep_merge(base[k], v)
            else:
                base[k] = v
        return base

    def _resolve_env_references(self, config_dict: Any) -> Any:
        """递归遍历字典和列表，解析并替换字符串中的环境变量占位符。
        
        识别类似 ${API_KEY} 或 ${API_KEY:default} 的格式，从 os.environ 中取值。
        
        Args:
            config_dict: 包含配置的字典、列表或单值字符串。
            
        Returns:
            完成环境变量解析和替换后的新数据结构。
            
        Raises:
            ConfigurationError: 当占位符对应的环境变量不存在且无默认值时抛出。
        """
        if isinstance(config_dict, dict):
            return {k: self._resolve_env_references(v) for k, v in config_dict.items()}
        elif isinstance(config_dict, list):
            return [self._resolve_env_references(v) for v in config_dict]
        elif isinstance(config_dict, str):
            pattern = re.compile(r'\$\{([A-Za-z0-9_]+)(?::([^}]*))?\}')
            
            def replacer(match: re.Match) -> str:
                var_name = match.group(1)
                default_val = match.group(2)
                
                if var_name in os.environ:
                    return os.environ[var_name]
                elif default_val is not None:
                    return default_val
                else:
                    raise ConfigurationError(f"Environment variable '{var_name}' not found and no default provided.")
            
            return pattern.sub(replacer, config_dict)
        else:
            return config_dict
