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
