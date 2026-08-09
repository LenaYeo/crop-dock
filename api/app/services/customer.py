from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.customer import Customer
from app.models.sales_order import SalesOrder, SalesOrderDetail


async def search_customers(
    db: AsyncSession, store_id: int, name: str | None = None, mobile: str | None = None,
) -> list[dict]:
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
            "id": r.id,
            "customer_code": r.customer_code,
            "name": r.name,
            "mobile": r.mobile or "",
            "address": r.address or "",
            "credit_balance": int(r.credit_balance),
        }
        for r in rows
    ]


async def get_customer_detail(
    db: AsyncSession, store_id: int, customer_id: int,
) -> dict | None:
    cust_stmt = select(Customer).where(Customer.store_id == store_id, Customer.id == customer_id)
    cust_result = await db.execute(cust_stmt)
    customer = cust_result.scalar_one_or_none()
    if not customer:
        return None

    stmt = (
        select(SalesOrder)
        .where(SalesOrder.store_id == store_id, SalesOrder.customer_id == customer.id)
        .order_by(SalesOrder.order_date.desc())
        .limit(50)
    )
    result = await db.execute(stmt)
    orders = result.scalars().all()

    return {
        "customer": {
            "id": customer.id,
            "customer_code": customer.customer_code,
            "name": customer.name,
            "mobile": customer.mobile or "",
            "address": customer.address or "",
            "credit_balance": int(customer.credit_balance),
        },
        "orders": [
            {
                "order_no": o.order_no,
                "order_date": str(o.order_date),
                "total_amount": int(o.total_amount),
            }
            for o in orders
        ],
    }


async def get_customer_sales(
    db: AsyncSession, store_id: int, customer_code: str,
    start_date: str | None = None, end_date: str | None = None,
) -> dict:
    """채팅 tool 호환 — customer_code로 조회."""
    cust_stmt = select(Customer).where(Customer.store_id == store_id, Customer.customer_code == customer_code)
    cust_result = await db.execute(cust_stmt)
    customer = cust_result.scalar_one_or_none()
    if not customer:
        return {"error": f"고객 코드 '{customer_code}'를 찾을 수 없습니다."}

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


async def update_customer(
    db: AsyncSession, store_id: int, customer_id: int, data: dict,
) -> dict | None:
    stmt = select(Customer).where(Customer.store_id == store_id, Customer.id == customer_id)
    result = await db.execute(stmt)
    customer = result.scalar_one_or_none()
    if not customer:
        return None
    for key, value in data.items():
        if value is not None:
            setattr(customer, key, value)
    await db.commit()
    await db.refresh(customer)
    return {
        "id": customer.id,
        "customer_code": customer.customer_code,
        "name": customer.name,
        "mobile": customer.mobile or "",
        "address": customer.address or "",
        "credit_balance": int(customer.credit_balance),
    }
