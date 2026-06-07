from __future__ import annotations

"""CLI 入口模块

提供 CodeCLI 应用程序的入口点，处理初始参数解析、日志配置及应用启动。
"""

import asyncio
import sys
import argparse
from pathlib import Path

from codecli.config.loader import ConfigLoader
from codecli.logger import setup_logging
from codecli.app import Application

def main() -> None:
    """CLI 入口点
    
    解析基础调试参数，初始化全局日志，然后启动异步事件循环。
    """
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--debug", action="store_true", help="启用调试模式")
    
    # 仅解析已知的 `--debug` 参数，其他的留给 ConfigLoader
    args, remaining_argv = parser.parse_known_args()
    
    setup_logging(debug=args.debug)
    
    global_path = Path.home() / ".codecli" / "config.json"
    project_path = Path.cwd() / ".codecli" / "config.json"
    loader = ConfigLoader(global_path, project_path)
    
    app_config = loader.load(remaining_argv)
    
    app = Application(app_config)
    
    print("CodeCLI MVP v1.0 Initialized")
    print(f"Model: {app_config.model.name}")
    
    try:
        asyncio.run(app.run())
    except KeyboardInterrupt:
        pass
