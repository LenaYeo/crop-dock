import asyncio
from datetime import date

import pytest
from sqlalchemy import select

from app.database import async_session, engine, Base
from app.models.customer import Customer
from app.models.product import Product
from app.models.sales_order import SalesOrder, SalesOrderDetail
from app.models.store import Store
from app.tools.store_data import get_customer_sales, get_inventory, get_sales_summary, search_customer


@pytest.fixture(scope="module")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(scope="module", autouse=True)
async def setup_db():
    """테스트용 DB 초기화 + 시드."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with async_session() as db:
        # 기존 데이터 확인
        result = await db.execute(select(Store).where(Store.store_code == "TEST_STORE"))
        if result.scalar_one_or_none():
            return

        store = Store(store_code="TEST_STORE", store_name="테스트매장")
        db.add(store)
        await db.flush()

        c1 = Customer(store_id=store.id, customer_code="TC001", name="테스트고객", mobile="010-1111-2222", credit_balance=30000)
        db.add(c1)
        await db.flush()

        p1 = Product(store_id=store.id, product_code="TP001", product_name="테스트살균제", category="살균제", unit="봉", unit_price=10000, stock_qty=20)
        p2 = Product(store_id=store.id, product_code="TP002", product_name="테스트살충제", category="살충제", unit="병", unit_price=20000, stock_qty=3)
        db.add_all([p1, p2])
        await db.flush()

        so1 = SalesOrder(store_id=store.id, order_no="TSO-001", customer_id=c1.id, order_date=date(2025, 7, 1), total_amount=30000)
        db.add(so1)
        await db.flush()

        db.add(SalesOrderDetail(sales_order_id=so1.id, product_id=p1.id, qty=2, unit_price=10000, amount=20000))
        db.add(SalesOrderDetail(sales_order_id=so1.id, product_id=p2.id, qty=1, unit_price=20000, amount=10000))
        await db.commit()

    yield

    # cleanup은 생략 — 테스트 DB에서 실행


async def _get_store_id() -> int:
    async with async_session() as db:
        result = await db.execute(select(Store.id).where(Store.store_code == "TEST_STORE"))
        return result.scalar_one()


@pytest.mark.asyncio
async def test_search_customer_by_name():
    store_id = await _get_store_id()
    results = await search_customer(store_id, name="테스트")
    assert len(results) >= 1
    assert results[0]["name"] == "테스트고객"
    assert results[0]["customer_code"] == "TC001"


@pytest.mark.asyncio
async def test_search_customer_by_mobile():
    store_id = await _get_store_id()
    results = await search_customer(store_id, mobile="1111")
    assert len(results) >= 1
    assert results[0]["mobile"] == "010-1111-2222"


@pytest.mark.asyncio
async def test_get_customer_sales():
    store_id = await _get_store_id()
    result = await get_customer_sales(store_id, customer_code="TC001")
    assert "error" not in result
    assert result["customer"]["name"] == "테스트고객"
    assert result["customer"]["credit_balance"] == 30000
    assert result["total_orders"] >= 1
    assert len(result["orders"][0]["items"]) == 2


@pytest.mark.asyncio
async def test_get_customer_sales_not_found():
    store_id = await _get_store_id()
    result = await get_customer_sales(store_id, customer_code="NOTEXIST")
    assert "error" in result


@pytest.mark.asyncio
async def test_get_inventory():
    store_id = await _get_store_id()
    results = await get_inventory(store_id)
    assert len(results) >= 2
    # stock_qty asc 정렬이므로 재고 적은 것이 먼저
    low_stock_items = [r for r in results if r["low_stock"]]
    assert len(low_stock_items) >= 1  # stock_qty=3인 살충제


@pytest.mark.asyncio
async def test_get_inventory_by_category():
    store_id = await _get_store_id()
    results = await get_inventory(store_id, category="살균제")
    assert len(results) >= 1
    assert all(r["category"] == "살균제" for r in results)


@pytest.mark.asyncio
async def test_get_sales_summary():
    store_id = await _get_store_id()
    results = await get_sales_summary(store_id, start_date="2025-01-01", end_date="2025-12-31")
    assert len(results) >= 1
    assert results[0]["order_count"] >= 1
    assert results[0]["total_amount"] > 0
