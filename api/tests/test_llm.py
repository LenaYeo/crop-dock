import json

import httpx
import pytest

from app.services.llm import LLMClient


class FakeTransport(httpx.AsyncBaseTransport):
    def __init__(self, response_body: dict):
        self._body = response_body

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=self._body)


@pytest.fixture
def fake_response():
    return {
        "choices": [
            {
                "message": {
                    "role": "assistant",
                    "content": "테스트 응답입니다.",
                },
                "finish_reason": "stop",
            }
        ],
        "usage": {"prompt_tokens": 10, "completion_tokens": 5},
    }


@pytest.fixture
def client_no_langfuse(fake_response):
    client = LLMClient()
    client._langfuse = None
    client._http = httpx.AsyncClient(transport=FakeTransport(fake_response))
    return client


@pytest.mark.asyncio
async def test_chat_returns_message(client_no_langfuse):
    result = await client_no_langfuse.chat(
        messages=[{"role": "user", "content": "안녕"}],
    )
    assert result["role"] == "assistant"
    assert result["content"] == "테스트 응답입니다."


@pytest.mark.asyncio
async def test_chat_with_tools(client_no_langfuse):
    tools = [{"type": "function", "function": {"name": "test", "parameters": {}}}]
    result = await client_no_langfuse.chat(
        messages=[{"role": "user", "content": "안녕"}],
        tools=tools,
    )
    assert result["role"] == "assistant"


class FakeStreamTransport(httpx.AsyncBaseTransport):
    def __init__(self, chunks: list[str]):
        self._chunks = chunks

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        assert body["stream"] is True

        lines = []
        for chunk_text in self._chunks:
            chunk = {
                "choices": [{"delta": {"content": chunk_text}}],
            }
            lines.append(f"data: {json.dumps(chunk)}\n")
        lines.append("data: [DONE]\n")
        content = "\n".join(lines).encode()
        return httpx.Response(200, content=content, headers={"content-type": "text/event-stream"})


@pytest.mark.asyncio
async def test_chat_stream_yields_chunks():
    client = LLMClient()
    client._langfuse = None
    client._http = httpx.AsyncClient(transport=FakeStreamTransport(["안녕", "하세요"]))
    chunks = []
    async for chunk in client.chat_stream(
        messages=[{"role": "user", "content": "테스트"}],
    ):
        chunks.append(chunk)
    assert chunks == ["안녕", "하세요"]
