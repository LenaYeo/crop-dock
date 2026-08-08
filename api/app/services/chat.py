import json

from sse_starlette.sse import ServerSentEvent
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

    # Langfuse: 대화 턴 전체를 하나의 trace로
    trace = None
    if llm_client.langfuse:
        trace = llm_client.langfuse.trace(
            name="chat-turn",
            user_id=user_id_str,
            session_id=session_id,
            input=user_content,
        )

    # 3. Tool 호출 루프 (동기 chat)
    for _ in range(MAX_TOOL_ROUNDS):
        response = await llm_client.chat(
            messages=llm_messages,
            tools=TOOL_DEFINITIONS,
            trace=trace,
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

            yield ServerSentEvent(data=json.dumps({'name': func_name, 'arguments': arguments}, ensure_ascii=False), event="tool_call")

            # Langfuse: tool 실행 span
            tool_span = trace.span(name=f"tool:{func_name}", input=arguments) if trace else None
            result_str = await execute_tool(func_name, arguments, store_id=user.store_id)
            if tool_span:
                tool_span.end(output=json.loads(result_str))

            yield ServerSentEvent(data=json.dumps({'name': func_name, 'result': json.loads(result_str)}, ensure_ascii=False), event="tool_result")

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
        trace=trace,
    ):
        collected += chunk
        yield ServerSentEvent(data=json.dumps({'content': chunk}, ensure_ascii=False))

    # 5. assistant 메시지 저장
    assistant_msg = Message(conversation_id=conversation_id, role="assistant", content=collected)
    db.add(assistant_msg)
    await db.commit()

    if trace:
        trace.update(output=collected)
    if llm_client.langfuse:
        llm_client.langfuse.flush()

    yield ServerSentEvent(data="{}", event="done")
