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
        self.langfuse: Langfuse | None = None
        if settings.langfuse_secret_key:
            self.langfuse = Langfuse(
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

    async def chat(
        self,
        messages: list[dict],
        tools: list[dict] | None = None,
        trace=None,
    ) -> dict:
        """Non-streaming chat completion. Returns the full response dict."""
        generation = None
        if trace:
            generation = trace.generation(name="llm-call", model=self._model, input=messages)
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
        if generation:
            generation.end(
                output=choice["message"],
                usage={"input": usage.get("prompt_tokens", 0), "output": usage.get("completion_tokens", 0)} if usage else None,
            )
        return choice["message"]

    async def chat_stream(
        self,
        messages: list[dict],
        tools: list[dict] | None = None,
        trace=None,
    ) -> AsyncGenerator[str, None]:
        """Streaming chat completion. Yields text content chunks."""
        generation = None
        if trace:
            generation = trace.generation(name="llm-stream", model=self._model, input=messages)
        body = self._build_body(messages, tools, stream=True)
        collected = ""
        try:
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
        finally:
            if generation:
                generation.end(output=collected)

    async def close(self) -> None:
        await self._http.aclose()
        if self.langfuse:
            self.langfuse.flush()


llm_client = LLMClient()
