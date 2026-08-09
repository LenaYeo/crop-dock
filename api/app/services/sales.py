from datetime import date

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.sales_order import SalesOrder, SalesOrderDetail


async def get_sales_summary(
    db: AsyncSession, store_id: int, start_date: str, end_date: str, group_by: str = "day",
) -> list[dict]:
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


async def list_orders(
    db: AsyncSession, store_id: int, start_date: str | None = None, end_date: str | None = None,
) -> list[dict]:
    stmt = (
        select(SalesOrder)
        .options(selectinload(SalesOrder.customer))
        .where(SalesOrder.store_id == store_id)
        .order_by(SalesOrder.order_date.desc())
    )
    if start_date:
        stmt = stmt.where(SalesOrder.order_date >= date.fromisoformat(start_date))
    if end_date:
        stmt = stmt.where(SalesOrder.order_date <= date.fromisoformat(end_date))
    stmt = stmt.limit(100)
    result = await db.execute(stmt)
    orders = result.scalars().all()
    return [
        {
            "id": o.id,
            "order_no": o.order_no,
            "order_date": str(o.order_date),
            "customer_name": o.customer.name if o.customer else None,
            "total_amount": int(o.total_amount),
            "items": [],
        }
        for o in orders
    ]


async def get_order_detail(
    db: AsyncSession, store_id: int, order_id: int,
) -> dict | None:
    stmt = (
        select(SalesOrder)
        .options(
            selectinload(SalesOrder.customer),
            selectinload(SalesOrder.details).selectinload(SalesOrderDetail.product),
        )
        .where(SalesOrder.store_id == store_id, SalesOrder.id == order_id)
    )
    result = await db.execute(stmt)
    o = result.scalar_one_or_none()
    if not o:
        return None
    return {
        "id": o.id,
        "order_no": o.order_no,
        "order_date": str(o.order_date),
        "customer_name": o.customer.name if o.customer else None,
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


async def update_order(
    db: AsyncSession, store_id: int, order_id: int, data: dict,
) -> dict | None:
    stmt = select(SalesOrder).where(SalesOrder.store_id == store_id, SalesOrder.id == order_id)
    result = await db.execute(stmt)
    order = result.scalar_one_or_none()
    if not order:
        return None
    for key, value in data.items():
        if value is not None:
            if key == "order_date":
                setattr(order, key, date.fromisoformat(value))
            else:
                setattr(order, key, value)
    await db.commit()
    await db.refresh(order)
    return {
        "id": order.id,
        "order_no": order.order_no,
        "order_date": str(order.order_date),
        "customer_name": None,
        "total_amount": int(order.total_amount),
        "items": [],
    }


async def delete_order(
    db: AsyncSession, store_id: int, order_id: int,
) -> bool:
    stmt = select(SalesOrder).where(SalesOrder.store_id == store_id, SalesOrder.id == order_id)
    result = await db.execute(stmt)
    order = result.scalar_one_or_none()
    if not order:
        return False
    await db.delete(order)
    await db.commit()
    return True
