from __future__ import annotations

import asyncio
import logging
from typing import Any

import tiktoken
from pydantic import BaseModel

logger = logging.getLogger(__name__)

class PricingConfig(BaseModel):
    """定价配置 (USD / 1M tokens)。
    
    Attributes:
        input_price: 每百万输入 Token 的美元价格。
        output_price: 每百万输出 Token 的美元价格。
    """
    input_price: float
    output_price: float

class TokenCounter:
    """Token 计数器，提供文本与消息的 Token 估算能力。"""

    def __init__(self, model_name: str) -> None:
        """初始化 Token 计数器。
        
        Args:
            model_name: 需要进行 Token 计数的模型名称。若模型无法识别，将回退到 cl100k_base。
        """
        self.model_name = model_name
        try:
            self._encoding = tiktoken.encoding_for_model(model_name)
        except KeyError:
            logger.warning("Unknown model '%s', falling back to cl100k_base", model_name)
            self._encoding = tiktoken.get_encoding("cl100k_base")

    def count_text(self, text: str) -> int:
        """同步方法：计算纯文本的 Token 数。
        
        Args:
            text: 待估算 Token 的文本。
            
        Returns:
            计算得到的 Token 数量。
        """
        return len(self._encoding.encode(text))

    async def count_text_async(self, text: str) -> int:
        """异步方法：计算大型纯文本（避免阻塞事件循环）。
        
        Args:
            text: 待估算 Token 的长文本。
            
        Returns:
            计算得到的 Token 数量。
        """
        return await asyncio.to_thread(self.count_text, text)

    def count_messages(self, messages: list[dict[str, Any]]) -> int:
        """计算完整对话上下文的 Token 数。
        
        目前提供一种近似算法：每条消息固定额外 +4 Tokens，并将所有字符串值的 Token 数相加，
        最后在结尾增加额外的开销。
        
        Args:
            messages: OpenAI Chat 消息列表结构。
            
        Returns:
            计算得到的总 Token 估算数量。
        """
        total = 0
        for msg in messages:
            total += 4
            for key, value in msg.items():
                if isinstance(value, str):
                    total += self.count_text(value)
        total += 2  # 结尾额外开销
        return total


class CostCalculator:
    """费用计算器，提供不同模型的费用估算。"""

    # 默认内置定价表 (每百万 Token，单位 USD)
    DEFAULT_PRICING: dict[str, PricingConfig] = {
        "gpt-4o": PricingConfig(input_price=5.0, output_price=15.0),
        "gpt-3.5-turbo": PricingConfig(input_price=0.5, output_price=1.5),
        "claude-3-opus-20240229": PricingConfig(input_price=15.0, output_price=75.0),
        "claude-3-haiku-20240307": PricingConfig(input_price=0.25, output_price=1.25),
    }

    def __init__(self, custom_pricing: dict[str, PricingConfig] | None = None) -> None:
        """初始化费用计算器。
        
        Args:
            custom_pricing: 自定义的模型定价表字典，可覆盖内置默认价格。
        """
        self.pricing_table = self.DEFAULT_PRICING.copy()
        if custom_pricing:
            self.pricing_table.update(custom_pricing)

    def estimate(self, model_name: str, input_tokens: int, output_tokens: int) -> float:
        """根据模型定价表计算总成本。
        
        Args:
            model_name: 使用的模型名称。
            input_tokens: 请求消耗的输入 Token 数量。
            output_tokens: 响应消耗的输出 Token 数量。
            
        Returns:
            预估的费用，单位为 USD。如果模型未配置，按 0 元处理并输出警告日志。
        """
        if model_name not in self.pricing_table:
            logger.warning("Model '%s' not found in pricing table, returning cost 0.0", model_name)
            return 0.0

        pricing = self.pricing_table[model_name]
        cost = (input_tokens * pricing.input_price / 1_000_000) + \
               (output_tokens * pricing.output_price / 1_000_000)
        return cost
