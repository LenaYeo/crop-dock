import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app


@pytest.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


@pytest.mark.asyncio
async def test_sales_summary(client):
    login_resp = await client.post("/auth/login", json={"store_code": "STORE001", "username": "admin", "password": "admin123"})
    token = login_resp.json()["access_token"]
    resp = await client.get("/sales/summary", params={"start_date": "2025-01-01", "end_date": "2026-12-31"}, headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


@pytest.mark.asyncio
async def test_list_orders(client):
    login_resp = await client.post("/auth/login", json={"store_code": "STORE001", "username": "admin", "password": "admin123"})
    token = login_resp.json()["access_token"]
    resp = await client.get("/sales/orders", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


@pytest.mark.asyncio
async def test_get_order_detail(client):
    login_resp = await client.post("/auth/login", json={"store_code": "STORE001", "username": "admin", "password": "admin123"})
    token = login_resp.json()["access_token"]
    list_resp = await client.get("/sales/orders", headers={"Authorization": f"Bearer {token}"})
    orders = list_resp.json()
    if not orders:
        pytest.skip("주문 데이터 없음")
    oid = orders[0]["id"]
    resp = await client.get(f"/sales/orders/{oid}", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    assert "items" in resp.json()


@pytest.mark.asyncio
async def test_get_order_not_found(client):
    login_resp = await client.post("/auth/login", json={"store_code": "STORE001", "username": "admin", "password": "admin123"})
    token = login_resp.json()["access_token"]
    resp = await client.get("/sales/orders/999999", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_patch_order(client):
    login_resp = await client.post("/auth/login", json={"store_code": "STORE001", "username": "admin", "password": "admin123"})
    token = login_resp.json()["access_token"]
    list_resp = await client.get("/sales/orders", headers={"Authorization": f"Bearer {token}"})
    orders = list_resp.json()
    if not orders:
        pytest.skip("주문 데이터 없음")
    oid = orders[0]["id"]
    resp = await client.patch(f"/sales/orders/{oid}", json={"total_amount": 50000}, headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    assert resp.json()["total_amount"] == 50000


@pytest.mark.asyncio
async def test_delete_order_not_found(client):
    login_resp = await client.post("/auth/login", json={"store_code": "STORE001", "username": "admin", "password": "admin123"})
    token = login_resp.json()["access_token"]
    resp = await client.delete("/sales/orders/999999", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 404
