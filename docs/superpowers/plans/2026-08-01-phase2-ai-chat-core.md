# Phase 2: AI 채팅 코어 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** LLM provider 추상화, 농진청 API Tool, Langfuse 트레이싱, 스트리밍 채팅 엔드포인트, 채팅 UI를 구현하여 사용자가 AI와 대화하고 농약 정보를 조회할 수 있는 동작하는 채팅 시스템을 만든다.

**Architecture:** FastAPI가 LLM provider(OpenAI-compatible API)를 추상화하여 채팅 엔드포인트에서 SSE 스트리밍으로 응답한다. LLM이 Tool 호출을 요청하면 api가 농진청 OpenAPI를 호출하고 결과를 LLM에 반환한다. 모든 LLM 호출은 Langfuse로 트레이싱된다. conversations/messages 테이블에 대화 이력을 저장하고, Next.js 프론트엔드가 SSE를 소비하여 실시간 채팅 UI를 제공한다.

**Tech Stack:** FastAPI, httpx (농진청 API + LLM API), Langfuse Python SDK, SSE (Server-Sent Events), Next.js 16, react-markdown

## Global Constraints

- Python 3.11+, async def 기본
- Pydantic v2 모델 사용
- TypeScript strict mode
- Next.js App Router 사용 (pages router 사용 금지)
- 패키지 매니저: pip (api), npm (web)
- DB: PostgreSQL 16
- 환경변수는 .env 파일로 관리 (git에 커밋하지 않음)
- 한글 커밋 메시지 가능, 변경 사유 중심
- LLM provider는 OpenAI-compatible API 인터페이스 사용 (로컬 LLM, Claude, OpenAI 모두 지원)
- 농진청 API 응답은 XML — xml.etree.ElementTree로 파싱
- 농진청 API rate limit: 10 TPS — asyncio.Semaphore로 제한

---

### Task 1: conversations/messages DB 모델 + 마이그레이션

**Files:**
- Create: `api/app/models/conversation.py`
- Create: `api/app/models/message.py`
- Modify: `api/app/models/__init__.py` — Conversation, Message 임포트 추가
- Modify: `api/alembic/env.py` — 새 모델 임포트 추가

**Interfaces:**
- Consumes: `Base` from `api/app/database.py`, `User` from `api/app/models/user.py`
- Produces:
  - `Conversation` 모델 (id, user_id FK, title, created_at, updated_at; relationship: user, messages)
  - `Message` 모델 (id, conversation_id FK, role, content, tool_calls JSONB, tool_call_id, created_at; relationship: conversation)

- [ ] **Step 1: api/app/models/conversation.py 작성**

```python
from datetime import datetime

from sqlalchemy import BigInteger, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Conversation(Base):
    __tablename__ = "conversations"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"), nullable=False)
    title: Mapped[str | None] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())

    user: Mapped["User"] = relationship()  # noqa: F821
    messages: Mapped[list["Message"]] = relationship(back_populates="conversation", order_by="Message.created_at")  # noqa: F821
```

- [ ] **Step 2: api/app/models/message.py 작성**

```python
from datetime import datetime

from sqlalchemy import BigInteger, ForeignKey, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Message(Base):
    __tablename__ = "messages"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    conversation_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("conversations.id"), nullable=False)
    role: Mapped[str] = mapped_column(String(10), nullable=False)  # user / assistant / tool
    content: Mapped[str | None] = mapped_column(Text)
    tool_calls: Mapped[dict | None] = mapped_column(JSONB)
    tool_call_id: Mapped[str | None] = mapped_column(String(50))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    conversation: Mapped["Conversation"] = relationship(back_populates="messages")  # noqa: F821
```

- [ ] **Step 3: api/app/models/__init__.py 수정**

```python
from app.models.conversation import Conversation
from app.models.message import Message
from app.models.store import Store
from app.models.user import User

__all__ = ["Conversation", "Message", "Store", "User"]
```

- [ ] **Step 4: api/alembic/env.py에 새 모델 임포트 추가**

기존 임포트 라인을 수정:

```python
from app.models import Conversation, Message, Store, User  # noqa: F401
```

- [ ] **Step 5: Python 구문 검증**

Run: `cd api && python3 -c "from app.models import Conversation, Message; print('OK')"`
Expected: `OK`

- [ ] **Step 6: 커밋**

```bash
git add api/app/models/ api/alembic/env.py
git commit -m "feat: conversations, messages 테이블 모델 추가"
```

---

### Task 2: LLM provider 추상화 + Langfuse 연동

**Files:**
- Create: `api/app/services/llm.py`
- Modify: `api/app/config.py` — LLM, Langfuse 설정 추가
- Modify: `api/requirements.txt` — langfuse 추가
- Modify: `docker-compose.yml` — Langfuse 컨테이너 추가
- Create: `api/tests/test_llm.py`

**Interfaces:**
- Consumes: `settings` from `api/app/config.py`
- Produces:
  - `LLMClient` 클래스:
    - `async def chat(messages: list[dict], tools: list[dict] | None = None, user_id: str | None = None, session_id: str | None = None) -> dict` — 동기 응답 (tool_calls 루프용)
    - `async def chat_stream(messages: list[dict], tools: list[dict] | None = None, user_id: str | None = None, session_id: str | None = None) -> AsyncGenerator[str, None]` — SSE 텍스트 청크 스트리밍
  - `llm_client` 모듈-레벨 인스턴스

- [ ] **Step 1: api/requirements.txt에 패키지 추가**

기존 내용 뒤에 추가:

```
langfuse==2.*
sse-starlette==2.*
```

- [ ] **Step 2: api/app/config.py에 설정 추가**

Settings 클래스에 필드 추가:

```python
    # LLM
    llm_base_url: str = "http://localhost:11434/v1"
    llm_api_key: str = "ollama"
    llm_model: str = "llama3.2"
    llm_max_tokens: int = 2048

    # Langfuse
    langfuse_public_key: str = ""
    langfuse_secret_key: str = ""
    langfuse_host: str = "http://localhost:3001"
```

- [ ] **Step 3: api/.env.example에 새 환경변수 추가**

기존 내용 뒤에 추가:

```
LLM_BASE_URL=http://localhost:11434/v1
LLM_API_KEY=ollama
LLM_MODEL=llama3.2
LANGFUSE_PUBLIC_KEY=
LANGFUSE_SECRET_KEY=
LANGFUSE_HOST=http://localhost:3001
```

- [ ] **Step 4: api/app/services/llm.py 작성**

```python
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
```

- [ ] **Step 5: docker-compose.yml에 Langfuse 추가**

`services` 섹션에 추가 (api 서비스 아래):

```yaml
  langfuse:
    image: langfuse/langfuse:2
    ports:
      - "3001:3000"
    environment:
      DATABASE_URL: postgresql://crop:crop@db:5432/cropdb
      NEXTAUTH_SECRET: langfuse-secret
      NEXTAUTH_URL: http://localhost:3001
      SALT: langfuse-salt
    depends_on:
      - db
```

- [ ] **Step 6: api/tests/test_llm.py 작성**

```python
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
```

- [ ] **Step 7: 테스트 실행**

Run: `cd api && pip install langfuse sse-starlette && pytest tests/test_llm.py -v`
Expected: 3개 테스트 PASS

- [ ] **Step 8: 커밋**

```bash
git add api/app/services/llm.py api/app/config.py api/requirements.txt api/.env.example api/tests/test_llm.py docker-compose.yml
git commit -m "feat: LLM provider 추상화 + Langfuse 트레이싱 연동"
```

---

### Task 3: 농진청 API Tool (search_pesticide, get_pesticide_detail)

**Files:**
- Create: `api/app/tools/__init__.py`
- Create: `api/app/tools/pesticide.py`
- Create: `api/app/tools/registry.py`
- Modify: `api/app/config.py` — 농진청 API 키 설정 추가
- Create: `api/tests/test_pesticide_tool.py`

**Interfaces:**
- Consumes: `settings` from `api/app/config.py`
- Produces:
  - `async def search_pesticide(cropName: str | None, diseaseWeedName: str | None, pestiKorName: str | None, compName: str | None) -> list[dict]`
  - `async def get_pesticide_detail(pestiCode: str, diseaseUseSeq: str) -> dict`
  - `TOOL_DEFINITIONS: list[dict]` — OpenAI function-calling 형식의 Tool 스키마
  - `async def execute_tool(name: str, arguments: dict) -> str` — Tool 이름과 인자를 받아 결과를 JSON 문자열로 반환

- [ ] **Step 1: api/app/config.py에 농진청 API 설정 추가**

Settings 클래스에 필드 추가:

```python
    # 농진청 API
    rda_api_key: str = ""
    rda_api_url: str = "https://psis.rda.go.kr/openApi/service.do"
```

- [ ] **Step 2: api/.env.example에 추가**

```
RDA_API_KEY=
RDA_API_URL=https://psis.rda.go.kr/openApi/service.do
```

- [ ] **Step 3: api/app/tools/__init__.py 빈 파일 생성**

- [ ] **Step 4: api/app/tools/pesticide.py 작성**

```python
import asyncio
import xml.etree.ElementTree as ET

import httpx

from app.config import settings

_semaphore = asyncio.Semaphore(10)
_http = httpx.AsyncClient(timeout=30.0)


def _parse_list_response(xml_text: str) -> tuple[int, list[dict]]:
    """SVC01 응답 XML을 파싱하여 (totalCount, items) 반환."""
    root = ET.fromstring(xml_text)

    error_code = root.findtext(".//errorCode")
    if error_code:
        error_msg = root.findtext(".//errorMsg", "알 수 없는 오류")
        raise RuntimeError(f"농진청 API 오류 ({error_code}): {error_msg}")

    total = int(root.findtext(".//totalCount", "0"))
    items = []
    for item in root.findall(".//item"):
        entry = {}
        for child in item:
            if child.text:
                entry[child.tag] = child.text
        items.append(entry)
    return total, items


def _parse_detail_response(xml_text: str) -> dict:
    """SVC02 응답 XML을 파싱하여 dict 반환."""
    root = ET.fromstring(xml_text)

    error_code = root.findtext(".//errorCode")
    if error_code:
        error_msg = root.findtext(".//errorMsg", "알 수 없는 오류")
        raise RuntimeError(f"농진청 API 오류 ({error_code}): {error_msg}")

    result = {}
    for child in root:
        if child.tag in ("errorCode", "errorMsg"):
            continue
        if child.text:
            result[child.tag] = child.text
    return result


async def search_pesticide(
    cropName: str | None = None,
    diseaseWeedName: str | None = None,
    pestiKorName: str | None = None,
    compName: str | None = None,
) -> list[dict]:
    """농진청 SVC01 — 조건에 맞는 농약 목록 조회 (최대 20건)."""
    params: dict[str, str] = {
        "apiKey": settings.rda_api_key,
        "serviceCode": "SVC01",
        "serviceType": "AA001",
        "displayCount": "20",
        "startPoint": "1",
    }
    if cropName:
        params["cropName"] = cropName
    if diseaseWeedName:
        params["diseaseWeedName"] = diseaseWeedName
    if pestiKorName:
        params["pestiKorName"] = pestiKorName
    if compName:
        params["compName"] = compName

    async with _semaphore:
        resp = await _http.get(settings.rda_api_url, params=params)
        resp.raise_for_status()

    _, items = _parse_list_response(resp.text)
    return items


async def get_pesticide_detail(pestiCode: str, diseaseUseSeq: str) -> dict:
    """농진청 SVC02 — 농약 상세정보 조회."""
    params = {
        "apiKey": settings.rda_api_key,
        "serviceCode": "SVC02",
        "pestiCode": pestiCode,
        "diseaseUseSeq": diseaseUseSeq,
    }

    async with _semaphore:
        resp = await _http.get(settings.rda_api_url, params=params)
        resp.raise_for_status()

    return _parse_detail_response(resp.text)
```

- [ ] **Step 5: api/app/tools/registry.py 작성**

```python
import json

from app.tools.pesticide import get_pesticide_detail, search_pesticide

TOOL_DEFINITIONS: list[dict] = [
    {
        "type": "function",
        "function": {
            "name": "search_pesticide",
            "description": "농진청 등록 농약 목록을 조건(작물명, 병해충명, 품목명, 회사명)으로 검색합니다. 모든 파라미터는 선택입니다.",
            "parameters": {
                "type": "object",
                "properties": {
                    "cropName": {"type": "string", "description": "작물명 (예: 벼, 사과, 고추)"},
                    "diseaseWeedName": {"type": "string", "description": "적용 병해충명 (예: 도열병, 탄저병)"},
                    "pestiKorName": {"type": "string", "description": "농약 품목명 (예: 메프로닐)"},
                    "compName": {"type": "string", "description": "제조/수입 회사명"},
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_pesticide_detail",
            "description": "농약 상세정보(독성, 희석배수, 안전사용기준)를 조회합니다. search_pesticide 결과의 pestiCode와 diseaseUseSeq를 사용합니다.",
            "parameters": {
                "type": "object",
                "properties": {
                    "pestiCode": {"type": "string", "description": "농약 품목 조회키 (search_pesticide 결과에서 획득)"},
                    "diseaseUseSeq": {"type": "string", "description": "병해충 상세 조회키 (search_pesticide 결과에서 획득)"},
                },
                "required": ["pestiCode", "diseaseUseSeq"],
            },
        },
    },
]

_TOOL_MAP = {
    "search_pesticide": search_pesticide,
    "get_pesticide_detail": get_pesticide_detail,
}


async def execute_tool(name: str, arguments: dict) -> str:
    """Tool 이름과 인자를 받아 실행하고, 결과를 JSON 문자열로 반환."""
    func = _TOOL_MAP.get(name)
    if func is None:
        return json.dumps({"error": f"알 수 없는 Tool: {name}"}, ensure_ascii=False)
    try:
        result = await func(**arguments)
        return json.dumps(result, ensure_ascii=False, default=str)
    except Exception as e:
        return json.dumps({"error": str(e)}, ensure_ascii=False)
```

- [ ] **Step 6: api/tests/test_pesticide_tool.py 작성**

```python
import json

import pytest

from app.tools.pesticide import _parse_detail_response, _parse_list_response
from app.tools.registry import TOOL_DEFINITIONS, execute_tool

SVC01_XML = """<?xml version="1.0" encoding="UTF-8"?>
<service>
    <totalCount>2</totalCount>
    <list>
        <item>
            <pestiCode>PC001</pestiCode>
            <diseaseUseSeq>DU001</diseaseUseSeq>
            <cropName>벼</cropName>
            <diseaseWeedName>도열병</diseaseWeedName>
            <useName>살균제</useName>
            <pestiKorName>메프로닐</pestiKorName>
            <pestiBrandName>테스트브랜드</pestiBrandName>
            <compName>테스트회사</compName>
            <dilutUnit>1000배</dilutUnit>
            <useSuittime>수확 14일전</useSuittime>
            <useNum>3회 이내</useNum>
        </item>
        <item>
            <pestiCode>PC002</pestiCode>
            <diseaseUseSeq>DU002</diseaseUseSeq>
            <cropName>벼</cropName>
            <diseaseWeedName>도열병</diseaseWeedName>
            <useName>살균제</useName>
            <pestiKorName>트리사이클라졸</pestiKorName>
            <pestiBrandName>블라스트킹</pestiBrandName>
            <compName>다른회사</compName>
            <dilutUnit>2000배</dilutUnit>
            <useSuittime>수확 21일전</useSuittime>
            <useNum>2회 이내</useNum>
        </item>
    </list>
</service>"""

SVC02_XML = """<?xml version="1.0" encoding="UTF-8"?>
<service>
    <pestiKorName>메프로닐</pestiKorName>
    <useName>살균제</useName>
    <compName>테스트회사</compName>
    <pestiBrandName>테스트브랜드</pestiBrandName>
    <pestiEngName>mepronil</pestiEngName>
    <regCpntQnty>50%</regCpntQnty>
    <toxicGubun>Ⅲ</toxicGubun>
    <toxicName>보통독성</toxicName>
    <fishToxicGubun>Ⅱ</fishToxicGubun>
    <cropName>벼</cropName>
    <diseaseWeedName>도열병</diseaseWeedName>
    <pestiUse>다발생기 경엽처리</pestiUse>
    <dilutUnit>1000배</dilutUnit>
    <useSuittime>수확 14일전</useSuittime>
    <useNum>3회 이내</useNum>
</service>"""

ERROR_XML = """<?xml version="1.0" encoding="UTF-8"?>
<service>
    <errorCode>ERR_101</errorCode>
    <errorMsg>인증키가 유효하지 않습니다.</errorMsg>
</service>"""


def test_parse_list_response():
    total, items = _parse_list_response(SVC01_XML)
    assert total == 2
    assert len(items) == 2
    assert items[0]["pestiCode"] == "PC001"
    assert items[0]["cropName"] == "벼"
    assert items[0]["useSuittime"] == "수확 14일전"
    assert items[1]["pestiKorName"] == "트리사이클라졸"


def test_parse_detail_response():
    result = _parse_detail_response(SVC02_XML)
    assert result["pestiKorName"] == "메프로닐"
    assert result["toxicName"] == "보통독성"
    assert result["dilutUnit"] == "1000배"
    assert result["useSuittime"] == "수확 14일전"
    assert result["useNum"] == "3회 이내"


def test_parse_error_response():
    with pytest.raises(RuntimeError, match="ERR_101"):
        _parse_list_response(ERROR_XML)


def test_parse_detail_error_response():
    with pytest.raises(RuntimeError, match="ERR_101"):
        _parse_detail_response(ERROR_XML)


def test_tool_definitions_structure():
    assert len(TOOL_DEFINITIONS) == 2
    names = [t["function"]["name"] for t in TOOL_DEFINITIONS]
    assert "search_pesticide" in names
    assert "get_pesticide_detail" in names
    detail_tool = next(t for t in TOOL_DEFINITIONS if t["function"]["name"] == "get_pesticide_detail")
    assert "pestiCode" in detail_tool["function"]["parameters"]["required"]
    assert "diseaseUseSeq" in detail_tool["function"]["parameters"]["required"]


@pytest.mark.asyncio
async def test_execute_tool_unknown():
    result = await execute_tool("nonexistent", {})
    parsed = json.loads(result)
    assert "error" in parsed
    assert "알 수 없는 Tool" in parsed["error"]
```

- [ ] **Step 7: 테스트 실행**

Run: `cd api && pytest tests/test_pesticide_tool.py -v`
Expected: 6개 테스트 PASS

- [ ] **Step 8: 커밋**

```bash
git add api/app/tools/ api/app/config.py api/.env.example api/tests/test_pesticide_tool.py
git commit -m "feat: 농진청 API Tool (search_pesticide, get_pesticide_detail)"
```

---

### Task 4: 채팅 엔드포인트 (SSE 스트리밍 + Tool 호출 루프)

**Files:**
- Create: `api/app/routers/chat.py`
- Create: `api/app/schemas/chat.py`
- Create: `api/app/services/chat.py`
- Modify: `api/app/main.py` — chat 라우터 등록
- Create: `api/tests/test_chat.py`

**Interfaces:**
- Consumes:
  - `get_current_user` from `api/app/routers/auth.py`
  - `get_db` from `api/app/database.py`
  - `LLMClient.chat()`, `LLMClient.chat_stream()` from `api/app/services/llm.py`
  - `TOOL_DEFINITIONS`, `execute_tool` from `api/app/tools/registry.py`
  - `Conversation`, `Message` from `api/app/models/`
- Produces:
  - `POST /chat/conversations` → `{"id": int, "title": str}` — 새 대화 생성
  - `GET /chat/conversations` → `[{"id": int, "title": str, "updated_at": str}]` — 대화 목록
  - `GET /chat/conversations/{id}/messages` → `[{"role": str, "content": str, ...}]` — 메시지 조회
  - `POST /chat/conversations/{id}/messages` (body: `{"content": str}`) → SSE 스트리밍 응답

- [ ] **Step 1: api/app/schemas/chat.py 작성**

```python
from datetime import datetime

from pydantic import BaseModel


class ConversationCreate(BaseModel):
    title: str | None = None


class ConversationResponse(BaseModel):
    id: int
    title: str | None
    updated_at: datetime

    model_config = {"from_attributes": True}


class MessageRequest(BaseModel):
    content: str


class MessageResponse(BaseModel):
    id: int
    role: str
    content: str | None
    tool_calls: dict | None = None
    tool_call_id: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}
```

- [ ] **Step 2: api/app/services/chat.py 작성**

```python
import json

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.conversation import Conversation
from app.models.message import Message
from app.models.user import User
from app.services.llm import llm_client
from app.tools.registry import TOOL_DEFINITIONS, execute_tool

SYSTEM_PROMPT_TEMPLATE = """당신은 농약 판매 매장의 AI 어시스턴트입니다.
매장명: {store_name}
현재 사용자: {user_name} ({role})

역할:
- 고객에게 적합한 농약을 추천할 때는 반드시 농진청 등록 정보를 기반으로 합니다
- 안전사용기준(수확 전 일수, 사용 횟수)을 항상 함께 안내합니다
- 매장 재고에 있는 제품을 우선 추천합니다
- 고객 구매 이력을 참고해서 맥락 있는 답변을 합니다"""

MAX_TOOL_ROUNDS = 5


async def create_conversation(db: AsyncSession, user: User, title: str | None = None) -> Conversation:
    conv = Conversation(user_id=user.id, title=title)
    db.add(conv)
    await db.commit()
    await db.refresh(conv)
    return conv


async def list_conversations(db: AsyncSession, user_id: int) -> list[Conversation]:
    stmt = (
        select(Conversation)
        .where(Conversation.user_id == user_id)
        .order_by(Conversation.updated_at.desc())
    )
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def get_conversation_messages(db: AsyncSession, conversation_id: int, user_id: int) -> list[Message]:
    stmt = (
        select(Message)
        .join(Conversation)
        .where(Conversation.id == conversation_id, Conversation.user_id == user_id)
        .order_by(Message.created_at)
    )
    result = await db.execute(stmt)
    return list(result.scalars().all())


def _build_system_message(user: User) -> dict:
    return {
        "role": "system",
        "content": SYSTEM_PROMPT_TEMPLATE.format(
            store_name=user.store.store_name,
            user_name=user.name,
            role=user.role,
        ),
    }


def _message_to_llm(msg: Message) -> dict:
    d: dict = {"role": msg.role, "content": msg.content or ""}
    if msg.tool_calls:
        d["tool_calls"] = msg.tool_calls
        d["content"] = None
    if msg.tool_call_id:
        d["tool_call_id"] = msg.tool_call_id
    return d


async def handle_chat_message(db: AsyncSession, conversation_id: int, user: User, user_content: str):
    """
    사용자 메시지를 처리하고 SSE 이벤트를 yield한다.
    Tool 호출이 필요하면 동기 chat()으로 루프를 돌고,
    최종 텍스트 응답은 chat_stream()으로 스트리밍한다.
    """
    # 1. 사용자 메시지 저장
    user_msg = Message(conversation_id=conversation_id, role="user", content=user_content)
    db.add(user_msg)
    await db.commit()

    # 대화 제목 자동 생성 (첫 메시지일 때)
    conv = await db.get(Conversation, conversation_id)
    if conv and not conv.title:
        conv.title = user_content[:50]
        await db.commit()

    # 2. 기존 메시지 히스토리 로드
    messages_db = await get_conversation_messages(db, conversation_id, user.id)
    llm_messages = [_build_system_message(user)]
    for m in messages_db:
        llm_messages.append(_message_to_llm(m))

    session_id = str(conversation_id)
    user_id_str = str(user.id)

    # 3. Tool 호출 루프 (동기 chat)
    for _ in range(MAX_TOOL_ROUNDS):
        response = await llm_client.chat(
            messages=llm_messages,
            tools=TOOL_DEFINITIONS,
            user_id=user_id_str,
            session_id=session_id,
        )

        tool_calls = response.get("tool_calls")
        if not tool_calls:
            break

        # Tool 호출 요청 메시지 저장
        tc_msg = Message(
            conversation_id=conversation_id,
            role="assistant",
            content=None,
            tool_calls=tool_calls,
        )
        db.add(tc_msg)
        await db.commit()
        llm_messages.append({"role": "assistant", "content": None, "tool_calls": tool_calls})

        # 각 Tool 실행
        for tc in tool_calls:
            func_name = tc["function"]["name"]
            arguments = json.loads(tc["function"]["arguments"]) if isinstance(tc["function"]["arguments"], str) else tc["function"]["arguments"]

            yield f"event: tool_call\ndata: {json.dumps({'name': func_name, 'arguments': arguments}, ensure_ascii=False)}\n\n"

            result_str = await execute_tool(func_name, arguments)

            yield f"event: tool_result\ndata: {json.dumps({'name': func_name, 'result': json.loads(result_str)}, ensure_ascii=False)}\n\n"

            tool_msg = Message(
                conversation_id=conversation_id,
                role="tool",
                content=result_str,
                tool_call_id=tc["id"],
            )
            db.add(tool_msg)
            await db.commit()
            llm_messages.append({"role": "tool", "content": result_str, "tool_call_id": tc["id"]})
    else:
        # Tool 루프 최대 횟수 도달 시, tool 없이 최종 응답
        pass

    # 4. 최종 텍스트 응답 — 스트리밍
    collected = ""
    async for chunk in llm_client.chat_stream(
        messages=llm_messages,
        user_id=user_id_str,
        session_id=session_id,
    ):
        collected += chunk
        yield f"data: {json.dumps({'content': chunk}, ensure_ascii=False)}\n\n"

    # 5. assistant 메시지 저장
    assistant_msg = Message(conversation_id=conversation_id, role="assistant", content=collected)
    db.add(assistant_msg)
    await db.commit()

    yield "event: done\ndata: {}\n\n"
```

- [ ] **Step 3: api/app/routers/chat.py 작성**

```python
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sse_starlette.sse import EventSourceResponse

from app.database import get_db
from app.models.conversation import Conversation
from app.models.user import User
from app.routers.auth import get_current_user
from app.schemas.chat import ConversationCreate, ConversationResponse, MessageRequest, MessageResponse
from app.services.chat import create_conversation, get_conversation_messages, handle_chat_message, list_conversations

router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("/conversations", response_model=ConversationResponse)
async def create_conv(
    body: ConversationCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    conv = await create_conversation(db, user, body.title)
    return conv


@router.get("/conversations", response_model=list[ConversationResponse])
async def list_convs(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await list_conversations(db, user.id)


@router.get("/conversations/{conversation_id}/messages", response_model=list[MessageResponse])
async def get_messages(
    conversation_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    messages = await get_conversation_messages(db, conversation_id, user.id)
    return messages


@router.post("/conversations/{conversation_id}/messages")
async def send_message(
    conversation_id: int,
    body: MessageRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    conv = await db.get(Conversation, conversation_id)
    if conv is None or conv.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="대화를 찾을 수 없습니다")

    return EventSourceResponse(
        handle_chat_message(db, conversation_id, user, body.content),
        media_type="text/event-stream",
    )
```

- [ ] **Step 4: api/app/main.py에 chat 라우터 등록**

기존 import 아래에 추가:

```python
from app.routers.chat import router as chat_router

app.include_router(chat_router)
```

- [ ] **Step 5: api/tests/test_chat.py 작성**

```python
import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app
from app.schemas.chat import ConversationResponse


@pytest.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


@pytest.fixture
async def auth_headers(client):
    resp = await client.post("/auth/login", json={
        "store_code": "STORE001",
        "username": "admin",
        "password": "admin123",
    })
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_create_conversation(client, auth_headers):
    resp = await client.post(
        "/chat/conversations",
        json={"title": "테스트 대화"},
        headers=auth_headers,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["title"] == "테스트 대화"
    assert "id" in data


@pytest.mark.asyncio
async def test_list_conversations(client, auth_headers):
    # 대화 생성
    await client.post("/chat/conversations", json={"title": "목록 테스트"}, headers=auth_headers)
    resp = await client.get("/chat/conversations", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)
    assert len(data) >= 1


@pytest.mark.asyncio
async def test_get_messages_empty(client, auth_headers):
    create_resp = await client.post("/chat/conversations", json={}, headers=auth_headers)
    conv_id = create_resp.json()["id"]
    resp = await client.get(f"/chat/conversations/{conv_id}/messages", headers=auth_headers)
    assert resp.status_code == 200
    assert resp.json() == []


@pytest.mark.asyncio
async def test_send_message_to_nonexistent_conversation(client, auth_headers):
    resp = await client.post(
        "/chat/conversations/999999/messages",
        json={"content": "안녕"},
        headers=auth_headers,
    )
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_conversations_require_auth(client):
    resp = await client.get("/chat/conversations")
    assert resp.status_code == 403
```

- [ ] **Step 6: 구문 검증**

Run: `cd api && python3 -c "from app.routers.chat import router; print('OK')"`
Expected: `OK`

- [ ] **Step 7: 커밋**

```bash
git add api/app/routers/chat.py api/app/schemas/chat.py api/app/services/chat.py api/app/main.py api/tests/test_chat.py
git commit -m "feat: 채팅 엔드포인트 (SSE 스트리밍 + Tool 호출 루프)"
```

---

### Task 5: 채팅 UI — 대화 목록 + 메시지 표시 + 스트리밍 입력

**Files:**
- Create: `web/src/lib/chat.ts`
- Create: `web/src/components/chat-message.tsx`
- Create: `web/src/components/chat-input.tsx`
- Create: `web/src/components/conversation-list.tsx`
- Modify: `web/src/app/(app)/chat/page.tsx` — 플레이스홀더를 실제 채팅 UI로 교체
- Create: `web/src/app/(app)/chat/[conversationId]/page.tsx`
- Modify: `web/src/app/(app)/layout.tsx` — user 컨텍스트를 children에 전달

**Interfaces:**
- Consumes:
  - `apiFetch` from `web/src/lib/api.ts`
  - `getAccessToken` from `web/src/lib/auth.ts`
  - `POST /chat/conversations`, `GET /chat/conversations`, `GET /chat/conversations/{id}/messages`, `POST /chat/conversations/{id}/messages` (SSE)
- Produces:
  - `/chat` 페이지: 대화 목록 + 새 대화 버튼
  - `/chat/[conversationId]` 페이지: 메시지 표시 + 스트리밍 입력 + 마크다운 렌더링

- [ ] **Step 1: npm 패키지 설치**

Run: `cd web && npm install react-markdown`

- [ ] **Step 2: web/src/lib/chat.ts 작성**

```typescript
import { apiFetch } from "./api";

export interface Conversation {
  id: number;
  title: string | null;
  updated_at: string;
}

export interface ChatMessage {
  id: number;
  role: "user" | "assistant" | "tool";
  content: string | null;
  tool_calls?: Record<string, unknown> | null;
  tool_call_id?: string | null;
  created_at: string;
}

export async function createConversation(title?: string): Promise<Conversation> {
  return apiFetch<Conversation>("/chat/conversations", {
    method: "POST",
    json: { title: title ?? null },
  });
}

export async function listConversations(): Promise<Conversation[]> {
  return apiFetch<Conversation[]>("/chat/conversations");
}

export async function getMessages(conversationId: number): Promise<ChatMessage[]> {
  return apiFetch<ChatMessage[]>(`/chat/conversations/${conversationId}/messages`);
}

export async function sendMessageSSE(
  conversationId: number,
  content: string,
  onChunk: (text: string) => void,
  onToolCall?: (name: string, args: Record<string, unknown>) => void,
  onToolResult?: (name: string, result: unknown) => void,
  onDone?: () => void,
): Promise<void> {
  const token = typeof window !== "undefined" ? localStorage.getItem("access_token") : null;
  const apiBase = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

  const resp = await fetch(`${apiBase}/chat/conversations/${conversationId}/messages`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: JSON.stringify({ content }),
  });

  if (!resp.ok) {
    throw new Error("메시지 전송 실패");
  }

  const reader = resp.body?.getReader();
  if (!reader) return;

  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop() ?? "";

    let currentEvent = "message";
    for (const line of lines) {
      if (line.startsWith("event: ")) {
        currentEvent = line.slice(7).trim();
      } else if (line.startsWith("data: ")) {
        const data = line.slice(6);
        try {
          const parsed = JSON.parse(data);
          if (currentEvent === "tool_call" && onToolCall) {
            onToolCall(parsed.name, parsed.arguments);
          } else if (currentEvent === "tool_result" && onToolResult) {
            onToolResult(parsed.name, parsed.result);
          } else if (currentEvent === "done") {
            onDone?.();
          } else if (parsed.content) {
            onChunk(parsed.content);
          }
        } catch {
          // 파싱 실패 무시
        }
        currentEvent = "message";
      }
    }
  }
  onDone?.();
}
```

- [ ] **Step 3: web/src/components/chat-message.tsx 작성**

```tsx
"use client";

import ReactMarkdown from "react-markdown";

interface ChatMessageProps {
  role: "user" | "assistant" | "tool";
  content: string | null;
}

export function ChatMessage({ role, content }: ChatMessageProps) {
  if (!content) return null;

  if (role === "user") {
    return (
      <div className="flex justify-end">
        <div className="max-w-[70%] rounded-2xl rounded-br-md bg-primary px-4 py-2 text-primary-foreground">
          <p className="text-sm whitespace-pre-wrap">{content}</p>
        </div>
      </div>
    );
  }

  if (role === "assistant") {
    return (
      <div className="flex justify-start">
        <div className="max-w-[70%] rounded-2xl rounded-bl-md bg-muted px-4 py-2">
          <div className="prose prose-sm max-w-none dark:prose-invert">
            <ReactMarkdown>{content}</ReactMarkdown>
          </div>
        </div>
      </div>
    );
  }

  // tool 메시지는 숨기거나 접힌 상태로 표시
  return null;
}
```

- [ ] **Step 4: web/src/components/chat-input.tsx 작성**

```tsx
"use client";

import { useState, useRef, useEffect } from "react";
import { Button } from "@/components/ui/button";
import { Send } from "lucide-react";

interface ChatInputProps {
  onSend: (content: string) => void;
  disabled?: boolean;
}

export function ChatInput({ onSend, disabled }: ChatInputProps) {
  const [value, setValue] = useState("");
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    if (textareaRef.current) {
      textareaRef.current.style.height = "auto";
      textareaRef.current.style.height = `${Math.min(textareaRef.current.scrollHeight, 160)}px`;
    }
  }, [value]);

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    const trimmed = value.trim();
    if (!trimmed || disabled) return;
    onSend(trimmed);
    setValue("");
  }

  function handleKeyDown(e: React.KeyboardEvent) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSubmit(e);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="flex items-end gap-2 border-t p-4">
      <textarea
        ref={textareaRef}
        value={value}
        onChange={(e) => setValue(e.target.value)}
        onKeyDown={handleKeyDown}
        placeholder="메시지를 입력하세요..."
        disabled={disabled}
        rows={1}
        className="flex-1 resize-none rounded-lg border bg-background px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-ring"
      />
      <Button type="submit" size="icon" disabled={disabled || !value.trim()}>
        <Send className="size-4" />
      </Button>
    </form>
  );
}
```

- [ ] **Step 5: web/src/components/conversation-list.tsx 작성**

```tsx
"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Button } from "@/components/ui/button";
import { Plus, MessageSquare } from "lucide-react";
import { type Conversation, createConversation, listConversations } from "@/lib/chat";
import { useRouter } from "next/navigation";
import { cn } from "@/lib/utils";

export function ConversationList() {
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const pathname = usePathname();
  const router = useRouter();

  useEffect(() => {
    listConversations().then(setConversations).catch(() => {});
  }, [pathname]);

  async function handleNew() {
    const conv = await createConversation();
    setConversations((prev) => [conv, ...prev]);
    router.push(`/chat/${conv.id}`);
  }

  return (
    <div className="flex h-full w-64 flex-col border-r bg-muted/20">
      <div className="flex items-center justify-between p-3">
        <span className="text-sm font-medium">대화 목록</span>
        <Button variant="ghost" size="icon" onClick={handleNew}>
          <Plus className="size-4" />
        </Button>
      </div>
      <div className="flex-1 overflow-y-auto">
        {conversations.map((conv) => {
          const active = pathname === `/chat/${conv.id}`;
          return (
            <Link
              key={conv.id}
              href={`/chat/${conv.id}`}
              className={cn(
                "flex items-center gap-2 px-3 py-2 text-sm transition-colors",
                active ? "bg-primary/10 text-primary" : "text-muted-foreground hover:bg-muted",
              )}
            >
              <MessageSquare className="size-3.5 shrink-0" />
              <span className="truncate">{conv.title ?? "새 대화"}</span>
            </Link>
          );
        })}
        {conversations.length === 0 && (
          <p className="p-3 text-center text-xs text-muted-foreground">대화가 없습니다</p>
        )}
      </div>
    </div>
  );
}
```

- [ ] **Step 6: web/src/app/(app)/chat/page.tsx 수정 — 대화 목록 화면**

```tsx
import { MessageSquare } from "lucide-react";

export default function ChatIndexPage() {
  return (
    <div className="flex h-full flex-col items-center justify-center gap-4 text-muted-foreground">
      <MessageSquare className="size-12" />
      <h2 className="text-xl font-medium">AI 채팅</h2>
      <p className="text-sm">왼쪽에서 대화를 선택하거나 새 대화를 시작하세요.</p>
    </div>
  );
}
```

- [ ] **Step 7: web/src/app/(app)/chat/[conversationId]/page.tsx 작성**

```tsx
"use client";

import { useEffect, useRef, useState, use } from "react";
import { ChatMessage } from "@/components/chat-message";
import { ChatInput } from "@/components/chat-input";
import { type ChatMessage as ChatMessageType, getMessages, sendMessageSSE } from "@/lib/chat";

export default function ChatConversationPage({ params }: { params: Promise<{ conversationId: string }> }) {
  const { conversationId } = use(params);
  const convId = Number(conversationId);

  const [messages, setMessages] = useState<ChatMessageType[]>([]);
  const [streamingContent, setStreamingContent] = useState("");
  const [isStreaming, setIsStreaming] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    getMessages(convId).then(setMessages).catch(() => {});
  }, [convId]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, streamingContent]);

  async function handleSend(content: string) {
    const userMsg: ChatMessageType = {
      id: Date.now(),
      role: "user",
      content,
      created_at: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, userMsg]);
    setIsStreaming(true);
    setStreamingContent("");

    try {
      await sendMessageSSE(
        convId,
        content,
        (chunk) => {
          setStreamingContent((prev) => prev + chunk);
        },
        undefined,
        undefined,
        () => {
          setStreamingContent((prev) => {
            if (prev) {
              const assistantMsg: ChatMessageType = {
                id: Date.now() + 1,
                role: "assistant",
                content: prev,
                created_at: new Date().toISOString(),
              };
              setMessages((msgs) => [...msgs, assistantMsg]);
            }
            return "";
          });
          setIsStreaming(false);
        },
      );
    } catch {
      setIsStreaming(false);
      setStreamingContent("");
    }
  }

  return (
    <div className="flex h-full flex-col">
      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        {messages
          .filter((m) => m.role !== "tool")
          .map((msg) => (
            <ChatMessage key={msg.id} role={msg.role as "user" | "assistant"} content={msg.content} />
          ))}
        {streamingContent && <ChatMessage role="assistant" content={streamingContent} />}
        <div ref={bottomRef} />
      </div>
      <ChatInput onSend={handleSend} disabled={isStreaming} />
    </div>
  );
}
```

- [ ] **Step 8: web/src/app/(app)/chat/layout.tsx 작성 — 대화 목록 사이드 패널**

```tsx
import { ConversationList } from "@/components/conversation-list";

export default function ChatLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex h-full">
      <ConversationList />
      <div className="flex-1">{children}</div>
    </div>
  );
}
```

- [ ] **Step 9: TypeScript 컴파일 검증**

Run: `cd web && npx tsc --noEmit`
Expected: 에러 없음

- [ ] **Step 10: 커밋**

```bash
git add web/src/lib/chat.ts web/src/components/chat-message.tsx web/src/components/chat-input.tsx web/src/components/conversation-list.tsx web/src/app/\(app\)/chat/
git commit -m "feat: 채팅 UI (대화 목록, 메시지 표시, SSE 스트리밍, 입력)"
```

---

## File Map (전체 — Phase 2에서 추가/수정되는 파일)

```
crop-dock/
├── api/
│   ├── app/
│   │   ├── config.py              ← [수정] LLM, Langfuse, 농진청 API 설정 추가
│   │   ├── main.py                ← [수정] chat 라우터 등록
│   │   ├── models/
│   │   │   ├── __init__.py        ← [수정] Conversation, Message 임포트
│   │   │   ├── conversation.py    ← [신규] Conversation 모델
│   │   │   └── message.py         ← [신규] Message 모델
│   │   ├── routers/
│   │   │   └── chat.py            ← [신규] /chat 엔드포인트 (대화 CRUD + SSE)
│   │   ├── schemas/
│   │   │   └── chat.py            ← [신규] 채팅 요청/응답 스키마
│   │   ├── services/
│   │   │   ├── chat.py            ← [신규] 채팅 비즈니스 로직 (Tool 루프 + 스트리밍)
│   │   │   └── llm.py             ← [신규] LLM provider 추상화 + Langfuse
│   │   └── tools/
│   │       ├── __init__.py        ← [신규]
│   │       ├── pesticide.py       ← [신규] 농진청 API 호출 + XML 파싱
│   │       └── registry.py        ← [신규] Tool 정의 + 실행 디스패치
│   ├── tests/
│   │   ├── test_llm.py            ← [신규] LLM 클라이언트 테스트 (mock)
│   │   ├── test_pesticide_tool.py ← [신규] 농진청 XML 파싱 테스트
│   │   └── test_chat.py           ← [신규] 채팅 엔드포인트 테스트
│   ├── requirements.txt           ← [수정] langfuse, sse-starlette 추가
│   └── .env.example               ← [수정] LLM, Langfuse, 농진청 설정 추가
├── web/
│   └── src/
│       ├── app/(app)/chat/
│       │   ├── page.tsx           ← [수정] 플레이스홀더 → 안내 메시지
│       │   ├── layout.tsx         ← [신규] 대화 목록 사이드 패널 레이아웃
│       │   └── [conversationId]/
│       │       └── page.tsx       ← [신규] 채팅 메시지 화면 (SSE 스트리밍)
│       ├── components/
│       │   ├── chat-message.tsx   ← [신규] 채팅 메시지 버블 (마크다운)
│       │   ├── chat-input.tsx     ← [신규] 채팅 입력 (textarea + 전송 버튼)
│       │   └── conversation-list.tsx ← [신규] 대화 목록 사이드 패널
│       └── lib/
│           └── chat.ts            ← [신규] 채팅 API 클라이언트 + SSE 소비
└── docker-compose.yml             ← [수정] Langfuse 컨테이너 추가
```
