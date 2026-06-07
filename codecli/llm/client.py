from __future__ import annotations

import logging
import asyncio
from typing import AsyncIterator, Any, Callable, TypeVar
from pydantic import BaseModel
from openai import AsyncOpenAI
import openai

from codecli.config.models import ModelConfig
from codecli.exceptions import LLMCommunicationError

logger = logging.getLogger(__name__)

class StreamChunk(BaseModel):
    """流式返回的数据块封装。
    
    Attributes:
        delta_content: 增量的文本内容。
        delta_tool_calls: 增量的工具调用参数列表。
        usage: API Token 消耗统计信息（通常在最后一块返回）。
    """
    delta_content: str | None = None
    delta_tool_calls: list[dict[str, Any]] | None = None
    usage: dict[str, int] | None = None

def _is_retryable_openai_error(e: BaseException) -> bool:
    """判断是否为可以重试的 openai 异常。
    
    Args:
        e: 捕获到的异常对象。
        
    Returns:
        bool: 如果是网络连接、超时、限流或服务端内部错误则返回 True，否则返回 False。
    """
    if isinstance(e, (openai.RateLimitError, openai.APITimeoutError, openai.InternalServerError, openai.APIConnectionError)):
        return True
    return False

T = TypeVar('T')

async def _with_retry(func: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
    """带有指数退避机制的异步重试包装函数。
    
    Args:
        func: 需要执行的异步目标函数。
        *args: 目标函数的位置参数。
        **kwargs: 目标函数的关键字参数。
        
    Returns:
        Any: 目标函数成功执行后的返回值。
        
    Raises:
        LLMCommunicationError: 当重试次数耗尽或遇到不可重试的异常时抛出。
    """
    max_retries = 3
    base_wait = 1.0
    
    for attempt in range(max_retries + 1):
        try:
            return await func(*args, **kwargs)
        except openai.APIError as e:
            if not _is_retryable_openai_error(e) or attempt >= max_retries:
                logger.error(f"LLM API retries exhausted: {e}")
                raise LLMCommunicationError(f"LLM communication failed after retries: {e}") from e
            
            wait_time = base_wait * (2 ** attempt)
            logger.warning(f"LLM API error ({type(e).__name__}): {e}. Retrying in {wait_time}s (attempt {attempt + 1}/{max_retries})...")
            await asyncio.sleep(wait_time)
        except Exception as e:
            logger.error(f"Unexpected error calling LLM: {e}")
            raise LLMCommunicationError(f"Unexpected error calling LLM: {e}") from e

class LLMClient:
    """LLM API 客户端封装。
    
    用于与 OpenAI 兼容的 API 服务进行通信，提供流式和非流式接口。
    """

    def __init__(self, config: ModelConfig) -> None:
        """初始化 LLM 客户端。
        
        Args:
            config: 模型配置信息（包含 API Key、Base URL 等）。
        """
        self._client = AsyncOpenAI(
            api_key=config.api_key,
            base_url=config.base_url,
        )
        self._model = config.name
        self._max_tokens = config.max_tokens
        self._temperature = config.temperature

    async def chat_no_stream(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """发起非流式的 Chat Completion 请求。
        
        Args:
            messages: 发送给模型的历史消息列表。
            tools: 可供模型调用的工具列表定义，默认为 None。
            
        Returns:
            dict[str, Any]: 完整的 Assistant 消息字典（包含 role, content, tool_calls 等）。
            
        Raises:
            LLMCommunicationError: 底层 API 调用出错或多次重试失败后抛出。
        """
        kwargs: dict[str, Any] = {
            "model": self._model,
            "messages": messages,
            "temperature": self._temperature,
            "max_tokens": self._max_tokens,
            "stream": False,
        }
        if tools:
            kwargs["tools"] = tools

        response = await _with_retry(self._client.chat.completions.create, **kwargs)
        return response.choices[0].message.model_dump()

    async def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        *,
        stream: bool = True,
    ) -> AsyncIterator[StreamChunk]:
        """发起流式的 Chat Completion 请求。
        
        Args:
            messages: 发送给模型的历史消息列表。
            tools: 可供模型调用的工具列表定义，默认为 None。
            stream: 是否开启流式传输，固定传入 True。
            
        Yields:
            StreamChunk: 包含 delta_content, delta_tool_calls, usage 信息的增量数据块。
            
        Raises:
            LLMCommunicationError: 底层 API 调用出错或多次重试失败后抛出。
        """
        kwargs: dict[str, Any] = {
            "model": self._model,
            "messages": messages,
            "temperature": self._temperature,
            "max_tokens": self._max_tokens,
            "stream": True,
            "stream_options": {"include_usage": True},
        }
        if tools:
            kwargs["tools"] = tools

        stream_response = await _with_retry(self._client.chat.completions.create, **kwargs)
        
        async for chunk in stream_response:
            delta_content = None
            delta_tool_calls = None
            usage_dict = None

            if chunk.choices:
                delta = chunk.choices[0].delta
                delta_content = delta.content
                if delta.tool_calls:
                    # 转换 tool_calls 为字典列表
                    delta_tool_calls = [tc.model_dump() for tc in delta.tool_calls]

            if chunk.usage:
                usage_dict = chunk.usage.model_dump()

            yield StreamChunk(
                delta_content=delta_content,
                delta_tool_calls=delta_tool_calls,
                usage=usage_dict,
            )
