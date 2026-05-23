import pytest
import respx
import httpx
from backend.llm_client import LLMClient


@pytest.mark.asyncio
@respx.mock
async def test_chat_completion_returns_text():
    respx.post("https://integrate.api.nvidia.com/v1/chat/completions").mock(
        return_value=httpx.Response(
            200,
            json={"choices": [{"message": {"role": "assistant", "content": "Hello, dater."}}]},
        )
    )
    client = LLMClient(
        base_url="https://integrate.api.nvidia.com/v1",
        api_key="fake",
        model="meta/llama-3.1-70b-instruct",
    )
    out = await client.complete([{"role": "user", "content": "say hi"}])
    assert out == "Hello, dater."


@pytest.mark.asyncio
@respx.mock
async def test_chat_completion_strips_whitespace():
    respx.post("https://integrate.api.nvidia.com/v1/chat/completions").mock(
        return_value=httpx.Response(
            200,
            json={"choices": [{"message": {"content": "  trimmed  \n"}}]},
        )
    )
    client = LLMClient("https://integrate.api.nvidia.com/v1", "fake", "model")
    out = await client.complete([{"role": "user", "content": "x"}])
    assert out == "trimmed"


@pytest.mark.asyncio
@respx.mock
async def test_chat_completion_raises_on_error():
    respx.post("https://integrate.api.nvidia.com/v1/chat/completions").mock(
        return_value=httpx.Response(500, json={"error": "boom"})
    )
    client = LLMClient("https://integrate.api.nvidia.com/v1", "fake", "model")
    with pytest.raises(httpx.HTTPStatusError):
        await client.complete([{"role": "user", "content": "x"}])
