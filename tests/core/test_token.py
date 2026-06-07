from __future__ import annotations

import pytest
from unittest.mock import MagicMock
from codecli.core.token import TokenCounter, CostCalculator, PricingConfig

@pytest.fixture(autouse=True)
def mock_tiktoken(mocker):
    # Mock tiktoken to avoid network calls
    mock_encoding = MagicMock()
    mock_encoding.encode.side_effect = lambda x: ["t"] * len(x.split())  # simple dummy: 1 token per word approx
    
    mocker.patch("codecli.core.token.tiktoken.encoding_for_model", return_value=mock_encoding)
    mocker.patch("codecli.core.token.tiktoken.get_encoding", return_value=mock_encoding)
    return mock_encoding

def test_token_counter_known_model():
    counter = TokenCounter("gpt-4o")
    count = counter.count_text("Hello, world!")
    # Our mock splits by space, so 2 words -> 2 tokens
    assert count == 2

def test_token_counter_unknown_model(mocker, mock_tiktoken):
    # Force encoding_for_model to raise KeyError to test fallback
    mocker.patch("codecli.core.token.tiktoken.encoding_for_model", side_effect=KeyError)
    counter = TokenCounter("unknown-magic-model")
    count = counter.count_text("Hello, world!")
    assert count == 2

@pytest.mark.asyncio
async def test_token_counter_async():
    counter = TokenCounter("gpt-4o")
    count = await counter.count_text_async("Hello, world!")
    assert count == 2

def test_cost_calculator_builtin():
    calc = CostCalculator()
    # gpt-4o builtin: input 5.0, output 15.0 per 1M
    cost = calc.estimate("gpt-4o", 1000, 1000)
    # 1000 * 5 / 1e6 + 1000 * 15 / 1e6 = 0.005 + 0.015 = 0.02
    assert cost == 0.02

def test_cost_calculator_custom():
    custom = {
        "my-model": PricingConfig(input_price=1.0, output_price=2.0)
    }
    calc = CostCalculator(custom_pricing=custom)
    cost = calc.estimate("my-model", 1000000, 0)
    assert cost == 1.0
    
def test_cost_calculator_unknown_model():
    calc = CostCalculator()
    # Unknown model should return 0.0
    cost = calc.estimate("some-weird-model", 1000, 1000)
    assert cost == 0.0

def test_token_counter_messages():
    counter = TokenCounter("gpt-4o")
    messages = [
        {"role": "system", "content": "You are a helpful assistant."},
        {"role": "user", "content": "Hello"}
    ]
    # In our mock:
    # msg1: role (1 word) -> 1 token, content (5 words) -> 5 tokens, plus base 4 = 10
    # msg2: role (1 word) -> 1 token, content (1 word) -> 1 token, plus base 4 = 6
    # Total msg overhead: 10 + 6 + 2 (ending) = 18 tokens
    count = counter.count_messages(messages)
    assert count == 18

