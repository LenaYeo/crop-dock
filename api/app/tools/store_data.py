from datetime import date

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import async_session
from app.models.customer import Customer
from app.models.product import Product
from app.models.sales_order import SalesOrder, SalesOrderDetail


async def search_customer(store_id: int, name: str | None = None, mobile: str | None = None) -> list[dict]:
    """고객 검색 (이름 또는 연락처)."""
    async with async_session() as db:
        stmt = select(Customer).where(Customer.store_id == store_id)
        if name:
            stmt = stmt.where(Customer.name.ilike(f"%{name}%"))
        if mobile:
            stmt = stmt.where(Customer.mobile.ilike(f"%{mobile}%"))
        stmt = stmt.limit(20)
        result = await db.execute(stmt)
        rows = result.scalars().all()
        return [
            {
                "customer_code": r.customer_code,
                "name": r.name,
                "mobile": r.mobile or "",
                "address": r.address or "",
                "credit_balance": int(r.credit_balance),
            }
            for r in rows
        ]


async def get_customer_sales(
    store_id: int,
    customer_code: str,
    start_date: str | None = None,
    end_date: str | None = None,
) -> dict:
    """고객별 구매 이력 + 외상 현황."""
    async with async_session() as db:
        # 고객 조회
        cust_stmt = select(Customer).where(Customer.store_id == store_id, Customer.customer_code == customer_code)
        cust_result = await db.execute(cust_stmt)
        customer = cust_result.scalar_one_or_none()
        if not customer:
            return {"error": f"고객 코드 '{customer_code}'를 찾을 수 없습니다."}

        # 매출 조회
        stmt = (
            select(SalesOrder)
            .options(selectinload(SalesOrder.details).selectinload(SalesOrderDetail.product))
            .where(SalesOrder.store_id == store_id, SalesOrder.customer_id == customer.id)
            .order_by(SalesOrder.order_date.desc())
        )
        if start_date:
            stmt = stmt.where(SalesOrder.order_date >= date.fromisoformat(start_date))
        if end_date:
            stmt = stmt.where(SalesOrder.order_date <= date.fromisoformat(end_date))
        stmt = stmt.limit(50)
        result = await db.execute(stmt)
        orders = result.scalars().all()

        return {
            "customer": {
                "name": customer.name,
                "mobile": customer.mobile or "",
                "credit_balance": int(customer.credit_balance),
            },
            "orders": [
                {
                    "order_no": o.order_no,
                    "order_date": str(o.order_date),
                    "total_amount": int(o.total_amount),
                    "items": [
                        {
                            "product_name": d.product.product_name,
                            "qty": int(d.qty),
                            "unit_price": int(d.unit_price),
                            "amount": int(d.amount),
                        }
                        for d in o.details
                    ],
                }
                for o in orders
            ],
            "total_orders": len(orders),
        }


async def get_sales_summary(
    store_id: int,
    start_date: str,
    end_date: str,
    group_by: str = "day",
) -> list[dict]:
    """기간별 매출 요약 (일별/월별)."""
    async with async_session() as db:
        if group_by == "month":
            date_label = func.to_char(SalesOrder.order_date, "YYYY-MM").label("period")
        else:
            date_label = func.to_char(SalesOrder.order_date, "YYYY-MM-DD").label("period")

        stmt = (
            select(
                date_label,
                func.count(SalesOrder.id).label("order_count"),
                func.sum(SalesOrder.total_amount).label("total_amount"),
            )
            .where(
                SalesOrder.store_id == store_id,
                SalesOrder.order_date >= date.fromisoformat(start_date),
                SalesOrder.order_date <= date.fromisoformat(end_date),
            )
            .group_by("period")
            .order_by("period")
        )
        result = await db.execute(stmt)
        rows = result.all()
        return [
            {
                "period": row.period,
                "order_count": row.order_count,
                "total_amount": int(row.total_amount) if row.total_amount else 0,
            }
            for row in rows
        ]


async def get_inventory(
    store_id: int,
    product_name: str | None = None,
    category: str | None = None,
) -> list[dict]:
    """재고 현황 조회. 부족 품목(stock_qty <= 5) 경고 포함."""
    async with async_session() as db:
        stmt = select(Product).where(Product.store_id == store_id)
        if product_name:
            stmt = stmt.where(Product.product_name.ilike(f"%{product_name}%"))
        if category:
            stmt = stmt.where(Product.category == category)
        stmt = stmt.order_by(Product.stock_qty.asc()).limit(50)
        result = await db.execute(stmt)
        rows = result.scalars().all()
        return [
            {
                "product_code": r.product_code,
                "product_name": r.product_name,
                "category": r.category or "",
                "unit": r.unit or "",
                "unit_price": int(r.unit_price),
                "stock_qty": r.stock_qty,
                "low_stock": r.stock_qty <= 5,
            }
            for r in rows
        ]
