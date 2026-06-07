from __future__ import annotations

import json
import datetime
from pathlib import Path

class CostTracker:
    """成本追踪器，将会话费用明细写入 JSON Lines 文件。"""
    
    def __init__(self, file_path: Path | str) -> None:
        """初始化成本追踪器并确保目标目录存在。
        
        Args:
            file_path: 用于保存 JSON Lines 日志的文件路径。
        """
        self.file_path = Path(file_path)
        self.file_path.parent.mkdir(parents=True, exist_ok=True)

    def add_record(self, model: str, input_tokens: int, output_tokens: int, cost_usd: float) -> None:
        """追加一条单次调用明细到日志文件中。
        
        Args:
            model: 模型名称。
            input_tokens: 请求消耗的输入 Token 数量。
            output_tokens: 响应消耗的输出 Token 数量。
            cost_usd: 此次调用的预估开销，单位为 USD。
        """
        record = {
            "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "model": model,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "cost_usd": cost_usd,
        }
        with self.file_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record) + "\n")
