from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.document import Document
from app.models.user import User
from app.schemas.memo import MemoCreate, MemoResponse
from app.services.auth import get_current_user
from app.services.ingest import ingest_document

router = APIRouter(prefix="/memos", tags=["memos"])


@router.post("", response_model=MemoResponse)
async def create_memo(
    body: MemoCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    doc = await ingest_document(
        title=body.title,
        content=body.content,
        doc_type="memo",
        store_id=user.store_id,
    )
    return MemoResponse(
        id=doc.id,
        title=doc.title,
        doc_type=doc.doc_type,
        created_at=doc.created_at.isoformat(),
    )


@router.get("", response_model=list[MemoResponse])
async def list_memos(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    stmt = (
        select(Document)
        .where(Document.doc_type == "memo", Document.store_id == user.store_id)
        .order_by(Document.created_at.desc())
    )
    result = await db.execute(stmt)
    docs = result.scalars().all()
    return [
        MemoResponse(id=d.id, title=d.title, doc_type=d.doc_type, created_at=d.created_at.isoformat())
        for d in docs
    ]


@router.delete("/{memo_id}", status_code=204)
async def delete_memo(
    memo_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(Document).where(
        Document.id == memo_id,
        Document.doc_type == "memo",
        Document.store_id == user.store_id,
    )
    result = await db.execute(stmt)
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="메모를 찾을 수 없습니다.")
    await db.delete(doc)
    await db.commit()
