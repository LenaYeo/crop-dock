import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app


@pytest.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


@pytest.mark.asyncio
async def test_list_customers(client):
    login_resp = await client.post("/auth/login", json={"store_code": "STORE001", "username": "admin", "password": "admin123"})
    token = login_resp.json()["access_token"]
    resp = await client.get("/customers", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


@pytest.mark.asyncio
async def test_list_customers_search(client):
    login_resp = await client.post("/auth/login", json={"store_code": "STORE001", "username": "admin", "password": "admin123"})
    token = login_resp.json()["access_token"]
    resp = await client.get("/customers", params={"name": "김"}, headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_get_customer_detail(client):
    login_resp = await client.post("/auth/login", json={"store_code": "STORE001", "username": "admin", "password": "admin123"})
    token = login_resp.json()["access_token"]
    list_resp = await client.get("/customers", headers={"Authorization": f"Bearer {token}"})
    customers = list_resp.json()
    if not customers:
        pytest.skip("고객 데이터 없음")
    cid = customers[0]["id"]
    resp = await client.get(f"/customers/{cid}", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    assert "customer" in resp.json()
    assert "orders" in resp.json()


@pytest.mark.asyncio
async def test_get_customer_not_found(client):
    login_resp = await client.post("/auth/login", json={"store_code": "STORE001", "username": "admin", "password": "admin123"})
    token = login_resp.json()["access_token"]
    resp = await client.get("/customers/999999", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_patch_customer(client):
    login_resp = await client.post("/auth/login", json={"store_code": "STORE001", "username": "admin", "password": "admin123"})
    token = login_resp.json()["access_token"]
    list_resp = await client.get("/customers", headers={"Authorization": f"Bearer {token}"})
    customers = list_resp.json()
    if not customers:
        pytest.skip("고객 데이터 없음")
    cid = customers[0]["id"]
    resp = await client.patch(f"/customers/{cid}", json={"address": "수정된 주소"}, headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    assert resp.json()["address"] == "수정된 주소"
