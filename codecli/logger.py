from __future__ import annotations

"""CodeCLI 日志系统配置

提供全局日志系统的初始化函数，确保结构化日志信息轮转存储到本地文件。
"""

import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

def setup_logging(debug: bool = False) -> None:
    """初始化全局日志系统。
    
    默认将日志写入到 ~/.codecli/logs/codecli.log，支持大小限制与文件轮转。
    如果开启调试模式，则同时向系统标准错误 (stderr) 输出日志。
    
    Args:
        debug: 是否开启调试模式。开启后会将 INFO 级别以上的日志同步输出至终端 stderr。
    """
    log_dir = Path.home() / ".codecli" / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    
    log_file = log_dir / "codecli.log"
    
    root_logger = logging.getLogger()
    # 根据是否 debug 设置 root logger 的级别，通常文件记录详细些，终端记录可能少些。
    # 这里根据需求，debug控制是否在终端输出，但可能也会调整整体级别。
    root_logger.setLevel(logging.DEBUG if debug else logging.INFO)
    
    formatter = logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")
    
    file_handler = RotatingFileHandler(
        log_file, maxBytes=10*1024*1024, backupCount=5, encoding="utf-8"
    )
    file_handler.setFormatter(formatter)
    root_logger.addHandler(file_handler)
    
    if debug:
        stream_handler = logging.StreamHandler(sys.stderr)
        stream_handler.setFormatter(formatter)
        root_logger.addHandler(stream_handler)
