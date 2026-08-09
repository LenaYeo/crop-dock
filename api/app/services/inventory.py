from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.product import Product


async def list_products(
    db: AsyncSession, store_id: int, product_name: str | None = None, category: str | None = None,
) -> list[dict]:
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
            "id": r.id,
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


async def update_product(
    db: AsyncSession, store_id: int, product_id: int, data: dict,
) -> dict | None:
    stmt = select(Product).where(Product.store_id == store_id, Product.id == product_id)
    result = await db.execute(stmt)
    product = result.scalar_one_or_none()
    if not product:
        return None
    for key, value in data.items():
        if value is not None:
            setattr(product, key, value)
    await db.commit()
    await db.refresh(product)
    return {
        "id": product.id,
        "product_code": product.product_code,
        "product_name": product.product_name,
        "category": product.category or "",
        "unit": product.unit or "",
        "unit_price": int(product.unit_price),
        "stock_qty": product.stock_qty,
        "low_stock": product.stock_qty <= 5,
    }
