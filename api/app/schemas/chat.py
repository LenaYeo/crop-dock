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
