from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.user import User
from app.routers.auth import get_current_user
from app.schemas.inventory import ProductResponse, ProductUpdate
from app.services.inventory import list_products, update_product

router = APIRouter(prefix="/inventory", tags=["inventory"])


@router.get("", response_model=list[ProductResponse])
async def get_inventory(
    product_name: str | None = None,
    category: str | None = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await list_products(db, user.store_id, product_name, category)


@router.patch("/{product_id}", response_model=ProductResponse)
async def patch_product(
    product_id: int,
    body: ProductUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await update_product(db, user.store_id, product_id, body.model_dump(exclude_unset=True))
    if result is None:
        raise HTTPException(status_code=404, detail="품목을 찾을 수 없습니다.")
    return result
