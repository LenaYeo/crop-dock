from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.user import User
from app.routers.auth import get_current_user
from app.schemas.sales import OrderResponse, OrderUpdate, SalesSummaryResponse
from app.services.sales import delete_order, get_order_detail, get_sales_summary, list_orders, update_order

router = APIRouter(prefix="/sales", tags=["sales"])


@router.get("/summary", response_model=list[SalesSummaryResponse])
async def sales_summary(
    start_date: str,
    end_date: str,
    group_by: str = "day",
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await get_sales_summary(db, user.store_id, start_date, end_date, group_by)


@router.get("/orders", response_model=list[OrderResponse])
async def sales_orders(
    start_date: str | None = None,
    end_date: str | None = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await list_orders(db, user.store_id, start_date, end_date)


@router.get("/orders/{order_id}", response_model=OrderResponse)
async def sales_order_detail(
    order_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await get_order_detail(db, user.store_id, order_id)
    if result is None:
        raise HTTPException(status_code=404, detail="주문을 찾을 수 없습니다.")
    return result


@router.patch("/orders/{order_id}", response_model=OrderResponse)
async def patch_order(
    order_id: int,
    body: OrderUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await update_order(db, user.store_id, order_id, body.model_dump(exclude_unset=True))
    if result is None:
        raise HTTPException(status_code=404, detail="주문을 찾을 수 없습니다.")
    return result


@router.delete("/orders/{order_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_order(
    order_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    deleted = await delete_order(db, user.store_id, order_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="주문을 찾을 수 없습니다.")
