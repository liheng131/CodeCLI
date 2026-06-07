from __future__ import annotations

import pytest
from unittest.mock import AsyncMock, MagicMock

from codecli.llm.client import LLMClient
from codecli.config.models import ModelConfig
from codecli.exceptions import LLMCommunicationError
import openai

@pytest.fixture
def mock_model_config():
    return ModelConfig(
        provider="openai",
        name="gpt-4o",
        api_key="test-key",
        base_url="https://api.openai.com/v1",
        max_tokens=100,
        temperature=0.0,
    )

@pytest.mark.asyncio
async def test_chat_no_stream_success(mock_model_config, mocker):
    client = LLMClient(config=mock_model_config)
    
    mock_create = AsyncMock()
    mock_message = MagicMock()
    mock_message.model_dump.return_value = {
        "role": "assistant",
        "content": "Hello, world!",
        "tool_calls": None
    }
    
    mock_choice = MagicMock()
    mock_choice.message = mock_message
    
    mock_response = MagicMock()
    mock_response.choices = [mock_choice]
    
    mock_create.return_value = mock_response
    
    mocker.patch.object(client._client.chat.completions, 'create', new=mock_create)
    
    messages = [{"role": "user", "content": "Hi"}]
    response = await client.chat_no_stream(messages=messages)
    
    assert response["role"] == "assistant"
    assert response["content"] == "Hello, world!"
    assert response["tool_calls"] is None
    
    mock_create.assert_called_once()
    _, kwargs = mock_create.call_args
    assert kwargs["messages"] == messages
    assert kwargs["model"] == "gpt-4o"
    assert kwargs["stream"] is False

@pytest.mark.asyncio
async def test_chat_stream_success(mock_model_config, mocker):
    client = LLMClient(config=mock_model_config)
    
    async def mock_stream_generator():
        chunk1 = mocker.MagicMock()
        chunk1.choices = [mocker.MagicMock(delta=mocker.MagicMock(content="Hello", tool_calls=None))]
        chunk1.usage = None
        yield chunk1
        
        chunk2 = mocker.MagicMock()
        chunk2.choices = [mocker.MagicMock(delta=mocker.MagicMock(content=" World", tool_calls=None))]
        chunk2.usage = None
        yield chunk2
        
        chunk3 = mocker.MagicMock()
        chunk3.choices = []
        chunk3.usage = mocker.MagicMock()
        chunk3.usage.model_dump.return_value = {"prompt_tokens": 10, "completion_tokens": 2, "total_tokens": 12}
        yield chunk3
        
    mock_create = AsyncMock()
    mock_create.return_value = mock_stream_generator()
    mocker.patch.object(client._client.chat.completions, 'create', new=mock_create)
    
    messages = [{"role": "user", "content": "Hi"}]
    chunks = []
    async for chunk in client.chat(messages=messages, stream=True):
        chunks.append(chunk)
        
    assert len(chunks) == 3
    assert chunks[0].delta_content == "Hello"
    assert chunks[1].delta_content == " World"
    assert chunks[2].usage == {"prompt_tokens": 10, "completion_tokens": 2, "total_tokens": 12}
    
    mock_create.assert_called_once()
    _, kwargs = mock_create.call_args
    assert kwargs["stream"] is True
    assert kwargs["stream_options"] == {"include_usage": True}

@pytest.mark.asyncio
async def test_chat_no_stream_retry_and_fail(mock_model_config, mocker):
    client = LLMClient(config=mock_model_config)
    
    mocker.patch("codecli.llm.client.asyncio.sleep", new_callable=AsyncMock)
    
    mock_create = AsyncMock(side_effect=openai.APIConnectionError(
        request=mocker.MagicMock()
    ))
    mocker.patch.object(client._client.chat.completions, 'create', new=mock_create)
    
    with pytest.raises(LLMCommunicationError) as exc_info:
        await client.chat_no_stream(messages=[{"role": "user", "content": "Hi"}])
        
    assert "LLM communication failed" in str(exc_info.value)
    assert mock_create.call_count == 4

@pytest.mark.asyncio
async def test_chat_no_stream_tool_calls(mock_model_config, mocker):
    client = LLMClient(config=mock_model_config)
    
    mock_create = AsyncMock()
    mock_message = MagicMock()
    mock_message.model_dump.return_value = {
        "role": "assistant",
        "content": None,
        "tool_calls": [{"id": "call_123", "type": "function", "function": {"name": "get_weather", "arguments": "{}"}}]
    }
    
    mock_choice = MagicMock()
    mock_choice.message = mock_message
    
    mock_response = MagicMock()
    mock_response.choices = [mock_choice]
    
    mock_create.return_value = mock_response
    
    mocker.patch.object(client._client.chat.completions, 'create', new=mock_create)
    
    messages = [{"role": "user", "content": "What's the weather?"}]
    tools = [{"type": "function", "function": {"name": "get_weather"}}]
    response = await client.chat_no_stream(messages=messages, tools=tools)
    
    assert response["role"] == "assistant"
    assert response["content"] is None
    assert response["tool_calls"][0]["function"]["name"] == "get_weather"
    
    mock_create.assert_called_once()
    _, kwargs = mock_create.call_args
    assert kwargs["tools"] == tools

@pytest.mark.asyncio
async def test_chat_stream_tool_calls(mock_model_config, mocker):
    client = LLMClient(config=mock_model_config)
    
    async def mock_stream_generator():
        # First chunk with tool name
        tc1 = mocker.MagicMock()
        tc1.model_dump.return_value = {"index": 0, "id": "call_123", "type": "function", "function": {"name": "get_weather", "arguments": ""}}
        chunk1 = mocker.MagicMock()
        chunk1.choices = [mocker.MagicMock(delta=mocker.MagicMock(content=None, tool_calls=[tc1]))]
        chunk1.usage = None
        yield chunk1
        
        # Second chunk with arguments
        tc2 = mocker.MagicMock()
        tc2.model_dump.return_value = {"index": 0, "function": {"arguments": '{"loc": ""}'}}
        chunk2 = mocker.MagicMock()
        chunk2.choices = [mocker.MagicMock(delta=mocker.MagicMock(content=None, tool_calls=[tc2]))]
        chunk2.usage = None
        yield chunk2
        
    mock_create = AsyncMock()
    mock_create.return_value = mock_stream_generator()
    mocker.patch.object(client._client.chat.completions, 'create', new=mock_create)
    
    messages = [{"role": "user", "content": "What's the weather?"}]
    tools = [{"type": "function", "function": {"name": "get_weather"}}]
    chunks = []
    async for chunk in client.chat(messages=messages, tools=tools, stream=True):
        chunks.append(chunk)
        
    assert len(chunks) == 2
    assert chunks[0].delta_tool_calls[0]["function"]["name"] == "get_weather"
    assert chunks[1].delta_tool_calls[0]["function"]["arguments"] == '{"loc": ""}'
