from app.database import async_session
from app.models.document import Document, DocumentChunk
from app.services.embedding import get_embedding


def _split_text(text: str, chunk_size: int = 500, overlap: int = 50) -> list[str]:
    """텍스트를 chunk_size 글자 단위로 분할. 겹침(overlap)을 둔다."""
    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        start = end - overlap
    return chunks


async def ingest_document(
    title: str,
    content: str,
    doc_type: str,
    source: str | None = None,
    store_id: int | None = None,
    chunk_size: int = 500,
) -> Document:
    """문서를 청크로 분할, 임베딩 생성, DB 저장."""
    chunks = _split_text(content, chunk_size=chunk_size)

    async with async_session() as db:
        doc = Document(title=title, source=source, doc_type=doc_type, store_id=store_id)
        db.add(doc)
        await db.flush()

        for idx, chunk_text in enumerate(chunks):
            vec = await get_embedding(chunk_text)
            chunk = DocumentChunk(
                document_id=doc.id,
                content=chunk_text,
                embedding=vec,
                chunk_index=idx,
            )
            db.add(chunk)

        await db.commit()
        await db.refresh(doc)
        return doc
