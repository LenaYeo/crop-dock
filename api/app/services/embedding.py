import httpx

from app.config import settings


async def get_embedding(text: str) -> list[float]:
    """OpenAI-compatible /v1/embeddings 엔드포인트를 호출하여 텍스트 벡터를 반환."""
    base_url = settings.llm_base_url.rstrip("/")
    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(
            f"{base_url}/embeddings",
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {settings.llm_api_key}",
            },
            json={
                "model": settings.embedding_model,
                "input": text,
            },
        )
        resp.raise_for_status()
        data = resp.json()
        return data["data"][0]["embedding"]
