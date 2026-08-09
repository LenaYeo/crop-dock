import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app


@pytest.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


@pytest.mark.asyncio
async def test_list_inventory(client):
    login_resp = await client.post("/auth/login", json={"store_code": "STORE001", "username": "admin", "password": "admin123"})
    token = login_resp.json()["access_token"]
    resp = await client.get("/inventory", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)
    if data:
        assert "low_stock" in data[0]


@pytest.mark.asyncio
async def test_list_inventory_filter(client):
    login_resp = await client.post("/auth/login", json={"store_code": "STORE001", "username": "admin", "password": "admin123"})
    token = login_resp.json()["access_token"]
    resp = await client.get("/inventory", params={"category": "살균제"}, headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_patch_product(client):
    login_resp = await client.post("/auth/login", json={"store_code": "STORE001", "username": "admin", "password": "admin123"})
    token = login_resp.json()["access_token"]
    list_resp = await client.get("/inventory", headers={"Authorization": f"Bearer {token}"})
    products = list_resp.json()
    if not products:
        pytest.skip("품목 데이터 없음")
    pid = products[0]["id"]
    resp = await client.patch(f"/inventory/{pid}", json={"stock_qty": 99}, headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    assert resp.json()["stock_qty"] == 99


@pytest.mark.asyncio
async def test_patch_product_not_found(client):
    login_resp = await client.post("/auth/login", json={"store_code": "STORE001", "username": "admin", "password": "admin123"})
    token = login_resp.json()["access_token"]
    resp = await client.patch("/inventory/999999", json={"stock_qty": 10}, headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 404
