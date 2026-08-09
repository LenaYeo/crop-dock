from app.database import async_session
from app.services.customer import get_customer_sales as _get_customer_sales
from app.services.customer import search_customers as _search_customers
from app.services.inventory import list_products as _list_products
from app.services.sales import get_sales_summary as _get_sales_summary


async def search_customer(store_id: int, name: str | None = None, mobile: str | None = None) -> list[dict]:
    """고객 검색 (이름 또는 연락처)."""
    async with async_session() as db:
        rows = await _search_customers(db, store_id, name, mobile)
        # service layer returns 'id', tool layer excludes it
        return [{k: v for k, v in r.items() if k != "id"} for r in rows]


async def get_customer_sales(
    store_id: int,
    customer_code: str,
    start_date: str | None = None,
    end_date: str | None = None,
) -> dict:
    """고객별 구매 이력 + 외상 현황."""
    async with async_session() as db:
        return await _get_customer_sales(db, store_id, customer_code, start_date, end_date)


async def get_sales_summary(
    store_id: int,
    start_date: str,
    end_date: str,
    group_by: str = "day",
) -> list[dict]:
    """기간별 매출 요약 (일별/월별)."""
    async with async_session() as db:
        return await _get_sales_summary(db, store_id, start_date, end_date, group_by)


async def get_inventory(
    store_id: int,
    product_name: str | None = None,
    category: str | None = None,
) -> list[dict]:
    """재고 현황 조회. 부족 품목(stock_qty <= 5) 경고 포함."""
    async with async_session() as db:
        rows = await _list_products(db, store_id, product_name, category)
        # service layer returns 'id', tool layer excludes it
        return [{k: v for k, v in r.items() if k != "id"} for r in rows]
