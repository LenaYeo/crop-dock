import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app


@pytest.fixture
async def auth_client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        resp = await c.post("/auth/login", json={"store_code": "STORE001", "username": "admin", "password": "admin123"})
        token = resp.json()["access_token"]
        c.headers["Authorization"] = f"Bearer {token}"
        yield c


@pytest.mark.asyncio
async def test_dashboard_summary(auth_client):
    resp = await auth_client.get("/dashboard/summary")
    assert resp.status_code == 200
    data = resp.json()
    assert "today_sales" in data
    assert "today_orders" in data
    assert "low_stock_count" in data
    assert "total_customers" in data
    assert isinstance(data["daily_sales"], list)
    assert isinstance(data["category_sales"], list)
    assert isinstance(data["low_stock_items"], list)
