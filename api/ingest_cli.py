"""문서 인제스트 CLI.

사용법:
  python ingest_cli.py --title "PLS 규정 안내" --type regulation --file docs/pls.txt
  python ingest_cli.py --title "매장 메모" --type memo --text "벼 도열병에는 메프로닐 추천"
"""
import argparse
import asyncio
import sys

from app.database import engine, Base
from app.services.ingest import ingest_document


async def main():
    parser = argparse.ArgumentParser(description="Crop-Dock 문서 인제스트")
    parser.add_argument("--title", required=True, help="문서 제목")
    parser.add_argument("--type", required=True, choices=["regulation", "guide", "memo"], help="문서 유형")
    parser.add_argument("--source", default=None, help="출처 URL 또는 파일 경로")
    parser.add_argument("--file", default=None, help="텍스트 파일 경로")
    parser.add_argument("--text", default=None, help="직접 입력 텍스트")
    parser.add_argument("--store-id", type=int, default=None, help="매장 ID (memo 타입일 때)")
    parser.add_argument("--chunk-size", type=int, default=500, help="청크 크기 (기본 500자)")
    args = parser.parse_args()

    if not args.file and not args.text:
        print("--file 또는 --text 중 하나를 지정하세요.", file=sys.stderr)
        sys.exit(1)

    if args.file:
        with open(args.file, encoding="utf-8") as f:
            content = f.read()
    else:
        content = args.text

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    doc = await ingest_document(
        title=args.title,
        content=content,
        doc_type=args.type,
        source=args.source or args.file,
        store_id=args.store_id,
        chunk_size=args.chunk_size,
    )
    print(f"인제스트 완료: document_id={doc.id}, title='{doc.title}', chunks={len(doc.chunks)}")


if __name__ == "__main__":
    asyncio.run(main())
