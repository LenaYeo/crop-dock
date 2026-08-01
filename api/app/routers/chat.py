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
