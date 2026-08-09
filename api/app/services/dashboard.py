from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.customer import Customer
from app.models.product import Product
from app.models.sales_order import SalesOrder, SalesOrderDetail


async def get_dashboard(db: AsyncSession, store_id: int) -> dict:
    today = date.today()
    week_ago = today - timedelta(days=6)

    # 오늘 매출/건수
    today_stmt = select(
        func.coalesce(func.sum(SalesOrder.total_amount), 0).label("sales"),
        func.count(SalesOrder.id).label("orders"),
    ).where(SalesOrder.store_id == store_id, SalesOrder.order_date == today)
    today_result = await db.execute(today_stmt)
    today_row = today_result.one()

    # 저재고
    low_stock_stmt = select(Product).where(Product.store_id == store_id, Product.stock_qty <= 5)
    low_stock_result = await db.execute(low_stock_stmt)
    low_stock_rows = low_stock_result.scalars().all()

    # 총 고객
    cust_count_stmt = select(func.count(Customer.id)).where(Customer.store_id == store_id)
    cust_count_result = await db.execute(cust_count_stmt)
    total_customers = cust_count_result.scalar() or 0

    # 7일 매출 추이
    daily_stmt = (
        select(
            func.to_char(SalesOrder.order_date, "YYYY-MM-DD").label("d"),
            func.coalesce(func.sum(SalesOrder.total_amount), 0).label("amount"),
        )
        .where(SalesOrder.store_id == store_id, SalesOrder.order_date >= week_ago, SalesOrder.order_date <= today)
        .group_by("d")
        .order_by("d")
    )
    daily_result = await db.execute(daily_stmt)
    daily_rows = daily_result.all()

    # 카테고리별 매출
    cat_stmt = (
        select(
            func.coalesce(Product.category, "기타").label("category"),
            func.coalesce(func.sum(SalesOrderDetail.amount), 0).label("amount"),
        )
        .join(SalesOrderDetail, SalesOrderDetail.product_id == Product.id)
        .join(SalesOrder, SalesOrder.id == SalesOrderDetail.sales_order_id)
        .where(SalesOrder.store_id == store_id)
        .group_by("category")
        .order_by(func.sum(SalesOrderDetail.amount).desc())
    )
    cat_result = await db.execute(cat_stmt)
    cat_rows = cat_result.all()

    return {
        "today_sales": int(today_row.sales),
        "today_orders": today_row.orders,
        "low_stock_count": len(low_stock_rows),
        "total_customers": total_customers,
        "daily_sales": [{"date": r.d, "amount": int(r.amount)} for r in daily_rows],
        "category_sales": [{"category": r.category, "amount": int(r.amount)} for r in cat_rows],
        "low_stock_items": [{"name": r.product_name, "qty": r.stock_qty, "unit": r.unit or ""} for r in low_stock_rows],
    }
