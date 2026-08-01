from collections.abc import AsyncGenerator
import json

import httpx
from langfuse import Langfuse

from app.config import settings


class LLMClient:
    def __init__(self) -> None:
        self._base_url = settings.llm_base_url.rstrip("/")
        self._api_key = settings.llm_api_key
        self._model = settings.llm_model
        self._max_tokens = settings.llm_max_tokens
        self._http = httpx.AsyncClient(timeout=120.0)
        self._langfuse: Langfuse | None = None
        if settings.langfuse_secret_key:
            self._langfuse = Langfuse(
                public_key=settings.langfuse_public_key,
                secret_key=settings.langfuse_secret_key,
                host=settings.langfuse_host,
            )

    def _headers(self) -> dict[str, str]:
        return {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self._api_key}",
        }

    def _build_body(self, messages: list[dict], tools: list[dict] | None, stream: bool) -> dict:
        body: dict = {
            "model": self._model,
            "messages": messages,
            "max_tokens": self._max_tokens,
            "stream": stream,
        }
        if tools:
            body["tools"] = tools
        return body

    def _start_trace(self, messages: list[dict], user_id: str | None, session_id: str | None):
        if not self._langfuse:
            return None, None
        trace = self._langfuse.trace(
            name="chat",
            user_id=user_id,
            session_id=session_id,
            input=messages[-1] if messages else None,
        )
        generation = trace.generation(
            name="llm-call",
            model=self._model,
            input=messages,
        )
        return trace, generation

    def _end_trace(self, trace, generation, output, usage: dict | None = None):
        if not generation:
            return
        generation.end(output=output, usage=usage)
        if self._langfuse:
            self._langfuse.flush()

    async def chat(
        self,
        messages: list[dict],
        tools: list[dict] | None = None,
        user_id: str | None = None,
        session_id: str | None = None,
    ) -> dict:
        """Non-streaming chat completion. Returns the full response dict."""
        trace, generation = self._start_trace(messages, user_id, session_id)
        body = self._build_body(messages, tools, stream=False)
        resp = await self._http.post(
            f"{self._base_url}/chat/completions",
            headers=self._headers(),
            json=body,
        )
        resp.raise_for_status()
        data = resp.json()
        choice = data["choices"][0]
        usage = data.get("usage")
        self._end_trace(
            trace,
            generation,
            output=choice["message"],
            usage={"input": usage.get("prompt_tokens", 0), "output": usage.get("completion_tokens", 0)} if usage else None,
        )
        return choice["message"]

    async def chat_stream(
        self,
        messages: list[dict],
        tools: list[dict] | None = None,
        user_id: str | None = None,
        session_id: str | None = None,
    ) -> AsyncGenerator[str, None]:
        """Streaming chat completion. Yields text content chunks."""
        trace, generation = self._start_trace(messages, user_id, session_id)
        body = self._build_body(messages, tools, stream=True)
        collected = ""
        async with self._http.stream(
            "POST",
            f"{self._base_url}/chat/completions",
            headers=self._headers(),
            json=body,
        ) as resp:
            resp.raise_for_status()
            async for line in resp.aiter_lines():
                if not line.startswith("data: "):
                    continue
                payload = line[len("data: "):]
                if payload.strip() == "[DONE]":
                    break
                chunk = json.loads(payload)
                delta = chunk["choices"][0].get("delta", {})
                text = delta.get("content", "")
                if text:
                    collected += text
                    yield text
        self._end_trace(trace, generation, output=collected)

    async def close(self) -> None:
        await self._http.aclose()
        if self._langfuse:
            self._langfuse.flush()


llm_client = LLMClient()
