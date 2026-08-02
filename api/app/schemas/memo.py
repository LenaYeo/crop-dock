from pydantic import BaseModel, Field


class MemoCreate(BaseModel):
    title: str = Field(..., max_length=200)
    content: str = Field(..., max_length=5000)


class MemoResponse(BaseModel):
    id: int
    title: str
    doc_type: str
    created_at: str

    model_config = {"from_attributes": True}
