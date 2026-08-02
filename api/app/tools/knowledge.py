from sqlalchemy import or_, select

from app.config import settings
from app.database import async_session
from app.models.document import Document, DocumentChunk
from app.services.embedding import get_embedding


async def search_knowledge(
    query: str,
    doc_type: str | None = None,
    top_k: int | None = None,
    store_id: int | None = None,
) -> list[dict]:
    """벡터 유사도 검색으로 관련 문서 청크를 반환."""
    k = top_k or settings.rag_top_k
    query_vec = await get_embedding(query)

    async with async_session() as db:
        distance_expr = DocumentChunk.embedding.cosine_distance(query_vec)

        stmt = (
            select(
                DocumentChunk.content,
                DocumentChunk.chunk_index,
                Document.title,
                Document.doc_type,
                Document.source,
                distance_expr.label("distance"),
            )
            .join(Document)
            .where(distance_expr <= (1 - settings.rag_similarity_threshold))
        )
        if doc_type:
            stmt = stmt.where(Document.doc_type == doc_type)
        if store_id is not None:
            stmt = stmt.where(or_(Document.doc_type != "memo", Document.store_id == store_id))
        stmt = stmt.order_by(distance_expr).limit(k)

        result = await db.execute(stmt)
        rows = result.all()

        return [
            {
                "title": row.title,
                "doc_type": row.doc_type,
                "source": row.source or "",
                "content": row.content,
                "relevance": round(1 - row.distance, 4),
            }
            for row in rows
        ]
