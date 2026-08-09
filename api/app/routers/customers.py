from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.user import User
from app.routers.auth import get_current_user
from app.schemas.customer import CustomerDetailResponse, CustomerResponse, CustomerUpdate
from app.services.customer import get_customer_detail, search_customers, update_customer

router = APIRouter(prefix="/customers", tags=["customers"])


@router.get("", response_model=list[CustomerResponse])
async def list_customers(
    name: str | None = None,
    mobile: str | None = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await search_customers(db, user.store_id, name, mobile)


@router.get("/{customer_id}", response_model=CustomerDetailResponse)
async def get_customer(
    customer_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await get_customer_detail(db, user.store_id, customer_id)
    if result is None:
        raise HTTPException(status_code=404, detail="고객을 찾을 수 없습니다.")
    return result


@router.patch("/{customer_id}", response_model=CustomerResponse)
async def patch_customer(
    customer_id: int,
    body: CustomerUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await update_customer(db, user.store_id, customer_id, body.model_dump(exclude_unset=True))
    if result is None:
        raise HTTPException(status_code=404, detail="고객을 찾을 수 없습니다.")
    return result
