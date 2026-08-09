# 매장 관리 페이지 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** POS 데이터를 조회/수정/삭제할 수 있는 4개 관리 페이지(고객, 재고, 매출, 대시보드)를 구현한다.

**Architecture:** 서비스 레이어(`services/`)가 쿼리 로직을 소유하고, router와 채팅 tool 모두 services를 직접 호출한다. 기존 `store_data.py`의 쿼리 로직을 `services/`로 이동하고, `registry.py`가 서비스 함수를 직접 참조하도록 변경한다.

**Tech Stack:** FastAPI, SQLAlchemy async, Pydantic v2, Next.js 16 App Router, TypeScript, Tailwind CSS, shadcn/ui, recharts

## Global Constraints

- Python 3.11+, 비동기 엔드포인트 (`async def`)
- Pydantic v2 (`model_config = {"from_attributes": True}`)
- Next.js App Router, `"use client"` 지시어
- 모든 BE 엔드포인트는 `get_current_user`로 인증, `user.store_id`로 데이터 격리
- 커밋 메시지 한글 가능
- 테스트: BE는 `pytest --asyncio-mode=auto`, FE는 없음
- 기존 `apiFetch` 유틸 사용 (`web/src/lib/api.ts`)
- shadcn/ui 컴포넌트 추가: `cd web && npx shadcn@latest add <component>`

---

### Task 1: 고객 서비스 레이어 + REST API

**Files:**
- Create: `api/app/services/customer.py`
- Create: `api/app/schemas/customer.py`
- Create: `api/app/routers/customers.py`
- Modify: `api/app/main.py:1-21`
- Create: `api/tests/test_customers.py`

**Interfaces:**
- Consumes: `app.database.get_db`, `app.routers.auth.get_current_user`, `app.models.customer.Customer`, `app.models.sales_order.SalesOrder`, `app.models.sales_order.SalesOrderDetail`
- Produces:
  - `services/customer.py`: `search_customers(db, store_id, name?, mobile?) -> list[dict]`, `get_customer_detail(db, store_id, customer_id) -> dict`, `update_customer(db, store_id, customer_id, data) -> dict`
  - `schemas/customer.py`: `CustomerResponse`, `CustomerUpdate`, `OrderSummary`, `CustomerDetailResponse`
  - `routers/customers.py`: `GET /customers`, `GET /customers/{id}`, `PATCH /customers/{id}`

- [ ] **Step 1: Create `api/app/schemas/customer.py`**

```python
from pydantic import BaseModel


class CustomerResponse(BaseModel):
    id: int
    customer_code: str
    name: str
    mobile: str | None
    address: str | None
    credit_balance: int

    model_config = {"from_attributes": True}


class CustomerUpdate(BaseModel):
    name: str | None = None
    mobile: str | None = None
    address: str | None = None
    credit_balance: int | None = None


class OrderSummary(BaseModel):
    order_no: str
    order_date: str
    total_amount: int


class CustomerDetailResponse(BaseModel):
    customer: CustomerResponse
    orders: list[OrderSummary]
```

- [ ] **Step 2: Create `api/app/services/customer.py`**

이 서비스는 dict를 반환한다 (채팅 tool 호환). router에서는 Pydantic 스키마로 변환.

```python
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
```

- [ ] **Step 3: Create `api/app/routers/customers.py`**

```python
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
```

- [ ] **Step 4: Register router in `api/app/main.py`**

`app.include_router(memos_router)` 줄 아래에 추가:

```python
from app.routers.customers import router as customers_router
# ... (기존 import/include 유지)
app.include_router(customers_router)
```

- [ ] **Step 5: Write test `api/tests/test_customers.py`**

```python
import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app


@pytest.fixture
async def auth_client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        resp = await c.post("/auth/login", json={"store_code": "STORE001", "username": "admin", "password": "admin123"})
        token = resp.json()["access_token"]
        c.headers["Authorization"] = f"Bearer {token}"
        yield c


@pytest.mark.asyncio
async def test_list_customers(auth_client):
    resp = await auth_client.get("/customers")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


@pytest.mark.asyncio
async def test_list_customers_search(auth_client):
    resp = await auth_client.get("/customers", params={"name": "김"})
    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_get_customer_detail(auth_client):
    # 먼저 목록 조회하여 id 획득
    list_resp = await auth_client.get("/customers")
    customers = list_resp.json()
    if not customers:
        pytest.skip("고객 데이터 없음")
    cid = customers[0]["id"]
    resp = await auth_client.get(f"/customers/{cid}")
    assert resp.status_code == 200
    assert "customer" in resp.json()
    assert "orders" in resp.json()


@pytest.mark.asyncio
async def test_get_customer_not_found(auth_client):
    resp = await auth_client.get("/customers/999999")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_patch_customer(auth_client):
    list_resp = await auth_client.get("/customers")
    customers = list_resp.json()
    if not customers:
        pytest.skip("고객 데이터 없음")
    cid = customers[0]["id"]
    resp = await auth_client.patch(f"/customers/{cid}", json={"address": "수정된 주소"})
    assert resp.status_code == 200
    assert resp.json()["address"] == "수정된 주소"
```

- [ ] **Step 6: Run tests**

Run: `cd api && pytest tests/test_customers.py -v`
Expected: All PASS

- [ ] **Step 7: Commit**

```bash
git add api/app/services/customer.py api/app/schemas/customer.py api/app/routers/customers.py api/app/main.py api/tests/test_customers.py
git commit -m "feat: 고객 관리 서비스 레이어 + REST API"
```

---

### Task 2: 재고 서비스 레이어 + REST API

**Files:**
- Create: `api/app/services/inventory.py`
- Create: `api/app/schemas/inventory.py`
- Create: `api/app/routers/inventory.py`
- Modify: `api/app/main.py`
- Create: `api/tests/test_inventory.py`

**Interfaces:**
- Consumes: `app.database.get_db`, `app.routers.auth.get_current_user`, `app.models.product.Product`
- Produces:
  - `services/inventory.py`: `list_products(db, store_id, product_name?, category?) -> list[dict]`, `update_product(db, store_id, product_id, data) -> dict | None`
  - `schemas/inventory.py`: `ProductResponse`, `ProductUpdate`
  - `routers/inventory.py`: `GET /inventory`, `PATCH /inventory/{id}`

- [ ] **Step 1: Create `api/app/schemas/inventory.py`**

```python
from pydantic import BaseModel


class ProductResponse(BaseModel):
    id: int
    product_code: str
    product_name: str
    category: str | None
    unit: str | None
    unit_price: int
    stock_qty: int
    low_stock: bool

    model_config = {"from_attributes": True}


class ProductUpdate(BaseModel):
    product_name: str | None = None
    category: str | None = None
    unit: str | None = None
    unit_price: int | None = None
    stock_qty: int | None = None
```

- [ ] **Step 2: Create `api/app/services/inventory.py`**

```python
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
```

- [ ] **Step 3: Create `api/app/routers/inventory.py`**

```python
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
```

- [ ] **Step 4: Register router in `api/app/main.py`**

```python
from app.routers.inventory import router as inventory_router
app.include_router(inventory_router)
```

- [ ] **Step 5: Write test `api/tests/test_inventory.py`**

```python
import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app


@pytest.fixture
async def auth_client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        resp = await c.post("/auth/login", json={"store_code": "STORE001", "username": "admin", "password": "admin123"})
        token = resp.json()["access_token"]
        c.headers["Authorization"] = f"Bearer {token}"
        yield c


@pytest.mark.asyncio
async def test_list_inventory(auth_client):
    resp = await auth_client.get("/inventory")
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)
    if data:
        assert "low_stock" in data[0]


@pytest.mark.asyncio
async def test_list_inventory_filter(auth_client):
    resp = await auth_client.get("/inventory", params={"category": "살균제"})
    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_patch_product(auth_client):
    list_resp = await auth_client.get("/inventory")
    products = list_resp.json()
    if not products:
        pytest.skip("품목 데이터 없음")
    pid = products[0]["id"]
    resp = await auth_client.patch(f"/inventory/{pid}", json={"stock_qty": 99})
    assert resp.status_code == 200
    assert resp.json()["stock_qty"] == 99


@pytest.mark.asyncio
async def test_patch_product_not_found(auth_client):
    resp = await auth_client.patch("/inventory/999999", json={"stock_qty": 10})
    assert resp.status_code == 404
```

- [ ] **Step 6: Run tests**

Run: `cd api && pytest tests/test_inventory.py -v`
Expected: All PASS

- [ ] **Step 7: Commit**

```bash
git add api/app/services/inventory.py api/app/schemas/inventory.py api/app/routers/inventory.py api/app/main.py api/tests/test_inventory.py
git commit -m "feat: 재고 관리 서비스 레이어 + REST API"
```

---

### Task 3: 매출 서비스 레이어 + REST API

**Files:**
- Create: `api/app/services/sales.py`
- Create: `api/app/schemas/sales.py`
- Create: `api/app/routers/sales.py`
- Modify: `api/app/main.py`
- Create: `api/tests/test_sales.py`

**Interfaces:**
- Consumes: `app.database.get_db`, `app.routers.auth.get_current_user`, `app.models.sales_order.SalesOrder`, `app.models.sales_order.SalesOrderDetail`
- Produces:
  - `services/sales.py`: `get_sales_summary(db, store_id, start_date, end_date, group_by) -> list[dict]`, `list_orders(db, store_id, start_date?, end_date?) -> list[dict]`, `get_order_detail(db, store_id, order_id) -> dict | None`, `update_order(db, store_id, order_id, data) -> dict | None`, `delete_order(db, store_id, order_id) -> bool`
  - `schemas/sales.py`: `SalesSummaryResponse`, `OrderDetailResponse`, `OrderResponse`, `OrderUpdate`
  - `routers/sales.py`: `GET /sales/summary`, `GET /sales/orders`, `GET /sales/orders/{id}`, `PATCH /sales/orders/{id}`, `DELETE /sales/orders/{id}`

- [ ] **Step 1: Create `api/app/schemas/sales.py`**

```python
from pydantic import BaseModel


class SalesSummaryResponse(BaseModel):
    period: str
    order_count: int
    total_amount: int


class OrderItemResponse(BaseModel):
    product_name: str
    qty: int
    unit_price: int
    amount: int


class OrderResponse(BaseModel):
    id: int
    order_no: str
    order_date: str
    customer_name: str | None
    total_amount: int
    items: list[OrderItemResponse] = []


class OrderUpdate(BaseModel):
    order_date: str | None = None
    customer_id: int | None = None
    total_amount: int | None = None
```

- [ ] **Step 2: Create `api/app/services/sales.py`**

```python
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
```

- [ ] **Step 3: Create `api/app/routers/sales.py`**

```python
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
```

- [ ] **Step 4: Register router in `api/app/main.py`**

```python
from app.routers.sales import router as sales_router
app.include_router(sales_router)
```

- [ ] **Step 5: Write test `api/tests/test_sales.py`**

```python
import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app


@pytest.fixture
async def auth_client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        resp = await c.post("/auth/login", json={"store_code": "STORE001", "username": "admin", "password": "admin123"})
        token = resp.json()["access_token"]
        c.headers["Authorization"] = f"Bearer {token}"
        yield c


@pytest.mark.asyncio
async def test_sales_summary(auth_client):
    resp = await auth_client.get("/sales/summary", params={"start_date": "2025-01-01", "end_date": "2026-12-31"})
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


@pytest.mark.asyncio
async def test_list_orders(auth_client):
    resp = await auth_client.get("/sales/orders")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


@pytest.mark.asyncio
async def test_get_order_detail(auth_client):
    list_resp = await auth_client.get("/sales/orders")
    orders = list_resp.json()
    if not orders:
        pytest.skip("주문 데이터 없음")
    oid = orders[0]["id"]
    resp = await auth_client.get(f"/sales/orders/{oid}")
    assert resp.status_code == 200
    assert "items" in resp.json()


@pytest.mark.asyncio
async def test_get_order_not_found(auth_client):
    resp = await auth_client.get("/sales/orders/999999")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_patch_order(auth_client):
    list_resp = await auth_client.get("/sales/orders")
    orders = list_resp.json()
    if not orders:
        pytest.skip("주문 데이터 없음")
    oid = orders[0]["id"]
    resp = await auth_client.patch(f"/sales/orders/{oid}", json={"total_amount": 50000})
    assert resp.status_code == 200
    assert resp.json()["total_amount"] == 50000


@pytest.mark.asyncio
async def test_delete_order_not_found(auth_client):
    resp = await auth_client.delete("/sales/orders/999999")
    assert resp.status_code == 404
```

- [ ] **Step 6: Run tests**

Run: `cd api && pytest tests/test_sales.py -v`
Expected: All PASS

- [ ] **Step 7: Commit**

```bash
git add api/app/services/sales.py api/app/schemas/sales.py api/app/routers/sales.py api/app/main.py api/tests/test_sales.py
git commit -m "feat: 매출 관리 서비스 레이어 + REST API"
```

---

### Task 4: 대시보드 서비스 + REST API

**Files:**
- Create: `api/app/services/dashboard.py`
- Create: `api/app/schemas/dashboard.py`
- Create: `api/app/routers/dashboard.py`
- Modify: `api/app/main.py`
- Create: `api/tests/test_dashboard.py`

**Interfaces:**
- Consumes: `app.database.get_db`, `app.routers.auth.get_current_user`, `app.models.customer.Customer`, `app.models.product.Product`, `app.models.sales_order.SalesOrder`, `app.models.sales_order.SalesOrderDetail`
- Produces:
  - `services/dashboard.py`: `get_dashboard(db, store_id) -> dict`
  - `schemas/dashboard.py`: `DashboardResponse`, `DailySales`, `CategorySales`, `LowStockItem`
  - `routers/dashboard.py`: `GET /dashboard/summary`

- [ ] **Step 1: Create `api/app/schemas/dashboard.py`**

```python
from pydantic import BaseModel


class DailySales(BaseModel):
    date: str
    amount: int


class CategorySales(BaseModel):
    category: str
    amount: int


class LowStockItem(BaseModel):
    name: str
    qty: int
    unit: str


class DashboardResponse(BaseModel):
    today_sales: int
    today_orders: int
    low_stock_count: int
    total_customers: int
    daily_sales: list[DailySales]
    category_sales: list[CategorySales]
    low_stock_items: list[LowStockItem]
```

- [ ] **Step 2: Create `api/app/services/dashboard.py`**

```python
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
```

- [ ] **Step 3: Create `api/app/routers/dashboard.py`**

```python
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.user import User
from app.routers.auth import get_current_user
from app.schemas.dashboard import DashboardResponse
from app.services.dashboard import get_dashboard

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/summary", response_model=DashboardResponse)
async def dashboard_summary(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await get_dashboard(db, user.store_id)
```

- [ ] **Step 4: Register router in `api/app/main.py`**

```python
from app.routers.dashboard import router as dashboard_router
app.include_router(dashboard_router)
```

- [ ] **Step 5: Write test `api/tests/test_dashboard.py`**

```python
import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app


@pytest.fixture
async def auth_client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        resp = await c.post("/auth/login", json={"store_code": "STORE001", "username": "admin", "password": "admin123"})
        token = resp.json()["access_token"]
        c.headers["Authorization"] = f"Bearer {token}"
        yield c


@pytest.mark.asyncio
async def test_dashboard_summary(auth_client):
    resp = await auth_client.get("/dashboard/summary")
    assert resp.status_code == 200
    data = resp.json()
    assert "today_sales" in data
    assert "today_orders" in data
    assert "low_stock_count" in data
    assert "total_customers" in data
    assert isinstance(data["daily_sales"], list)
    assert isinstance(data["category_sales"], list)
    assert isinstance(data["low_stock_items"], list)
```

- [ ] **Step 6: Run tests**

Run: `cd api && pytest tests/test_dashboard.py -v`
Expected: All PASS

- [ ] **Step 7: Commit**

```bash
git add api/app/services/dashboard.py api/app/schemas/dashboard.py api/app/routers/dashboard.py api/app/main.py api/tests/test_dashboard.py
git commit -m "feat: 대시보드 서비스 레이어 + REST API"
```

---

### Task 5: registry.py가 services를 직접 참조하도록 변경

**Files:**
- Modify: `api/app/tools/registry.py:1-12,178-192`
- Modify: `api/app/tools/store_data.py` (전체 — 내용을 services 호출로 교체)
- Modify: `api/tests/test_store_data_tool.py` (import 경로 변경)

**Interfaces:**
- Consumes: `app.services.customer.search_customers`, `app.services.customer.get_customer_sales`, `app.services.inventory.list_products`, `app.services.sales.get_sales_summary` (Task 1-3에서 생성)
- Produces: `execute_tool`의 동작은 변경 없음. `store_data.py`의 함수들이 services를 호출하도록 변경.

- [ ] **Step 1: `api/app/tools/store_data.py`를 services 호출로 교체**

기존 쿼리 로직을 전부 제거하고, services 호출 래퍼로 교체. 채팅 tool은 `store_id`를 직접 받으므로 자체 세션을 열어야 함:

```python
from app.database import async_session
from app.services.customer import get_customer_sales as _get_customer_sales
from app.services.customer import search_customers as _search_customers
from app.services.inventory import list_products as _list_products
from app.services.sales import get_sales_summary as _get_sales_summary


async def search_customer(store_id: int, name: str | None = None, mobile: str | None = None) -> list[dict]:
    async with async_session() as db:
        return await _search_customers(db, store_id, name, mobile)


async def get_customer_sales(
    store_id: int, customer_code: str, start_date: str | None = None, end_date: str | None = None,
) -> dict:
    async with async_session() as db:
        return await _get_customer_sales(db, store_id, customer_code, start_date, end_date)


async def get_sales_summary(
    store_id: int, start_date: str, end_date: str, group_by: str = "day",
) -> list[dict]:
    async with async_session() as db:
        return await _get_sales_summary(db, store_id, start_date, end_date, group_by)


async def get_inventory(
    store_id: int, product_name: str | None = None, category: str | None = None,
) -> list[dict]:
    async with async_session() as db:
        return await _list_products(db, store_id, product_name, category)
```

- [ ] **Step 2: Run existing store_data tests to verify no regression**

Run: `cd api && pytest tests/test_store_data_tool.py -v`
Expected: All PASS (same behavior, different internal implementation)

- [ ] **Step 3: Run full test suite**

Run: `cd api && pytest -v`
Expected: All PASS

- [ ] **Step 4: Commit**

```bash
git add api/app/tools/store_data.py
git commit -m "refactor: store_data.py가 services 레이어를 호출하도록 변경"
```

---

### Task 6: 프론트엔드 API 함수 + 고객 관리 페이지

**Files:**
- Create: `web/src/lib/store.ts`
- Create: `web/src/app/(app)/customers/page.tsx`
- Modify: `web/src/components/sidebar.tsx:13` (`enabled: false` → `true`)

**Interfaces:**
- Consumes: `web/src/lib/api.ts` (`apiFetch`), BE endpoints `GET/PATCH /customers`, `GET /customers/{id}`
- Produces: `fetchCustomers()`, `fetchCustomerDetail()`, `updateCustomer()`, `fetchProducts()`, `updateProduct()`, `fetchSalesSummary()`, `fetchOrders()`, `fetchOrderDetail()`, `updateOrder()`, `deleteOrder()`, `fetchDashboard()`

- [ ] **Step 1: Create `web/src/lib/store.ts`**

```typescript
import { apiFetch } from "./api";

// --- 타입 ---

export interface Customer {
  id: number;
  customer_code: string;
  name: string;
  mobile: string | null;
  address: string | null;
  credit_balance: number;
}

export interface OrderSummary {
  order_no: string;
  order_date: string;
  total_amount: number;
}

export interface CustomerDetail {
  customer: Customer;
  orders: OrderSummary[];
}

export interface Product {
  id: number;
  product_code: string;
  product_name: string;
  category: string | null;
  unit: string | null;
  unit_price: number;
  stock_qty: number;
  low_stock: boolean;
}

export interface SalesSummary {
  period: string;
  order_count: number;
  total_amount: number;
}

export interface OrderItem {
  product_name: string;
  qty: number;
  unit_price: number;
  amount: number;
}

export interface Order {
  id: number;
  order_no: string;
  order_date: string;
  customer_name: string | null;
  total_amount: number;
  items: OrderItem[];
}

export interface DailySales {
  date: string;
  amount: number;
}

export interface CategorySales {
  category: string;
  amount: number;
}

export interface LowStockItem {
  name: string;
  qty: number;
  unit: string;
}

export interface Dashboard {
  today_sales: number;
  today_orders: number;
  low_stock_count: number;
  total_customers: number;
  daily_sales: DailySales[];
  category_sales: CategorySales[];
  low_stock_items: LowStockItem[];
}

// --- 고객 ---

export async function fetchCustomers(name?: string, mobile?: string): Promise<Customer[]> {
  const params = new URLSearchParams();
  if (name) params.set("name", name);
  if (mobile) params.set("mobile", mobile);
  const qs = params.toString();
  return apiFetch<Customer[]>(`/customers${qs ? `?${qs}` : ""}`);
}

export async function fetchCustomerDetail(id: number): Promise<CustomerDetail> {
  return apiFetch<CustomerDetail>(`/customers/${id}`);
}

export async function updateCustomer(id: number, data: Partial<Customer>): Promise<Customer> {
  return apiFetch<Customer>(`/customers/${id}`, { method: "PATCH", json: data });
}

// --- 재고 ---

export async function fetchProducts(productName?: string, category?: string): Promise<Product[]> {
  const params = new URLSearchParams();
  if (productName) params.set("product_name", productName);
  if (category) params.set("category", category);
  const qs = params.toString();
  return apiFetch<Product[]>(`/inventory${qs ? `?${qs}` : ""}`);
}

export async function updateProduct(id: number, data: Partial<Product>): Promise<Product> {
  return apiFetch<Product>(`/inventory/${id}`, { method: "PATCH", json: data });
}

// --- 매출 ---

export async function fetchSalesSummary(startDate: string, endDate: string, groupBy: string = "day"): Promise<SalesSummary[]> {
  return apiFetch<SalesSummary[]>(`/sales/summary?start_date=${startDate}&end_date=${endDate}&group_by=${groupBy}`);
}

export async function fetchOrders(startDate?: string, endDate?: string): Promise<Order[]> {
  const params = new URLSearchParams();
  if (startDate) params.set("start_date", startDate);
  if (endDate) params.set("end_date", endDate);
  const qs = params.toString();
  return apiFetch<Order[]>(`/sales/orders${qs ? `?${qs}` : ""}`);
}

export async function fetchOrderDetail(id: number): Promise<Order> {
  return apiFetch<Order>(`/sales/orders/${id}`);
}

export async function updateOrder(id: number, data: Record<string, unknown>): Promise<Order> {
  return apiFetch<Order>(`/sales/orders/${id}`, { method: "PATCH", json: data });
}

export async function deleteOrder(id: number): Promise<void> {
  await apiFetch(`/sales/orders/${id}`, { method: "DELETE" });
}

// --- 대시보드 ---

export async function fetchDashboard(): Promise<Dashboard> {
  return apiFetch<Dashboard>("/dashboard/summary");
}
```

- [ ] **Step 2: Create `web/src/app/(app)/customers/page.tsx`**

```tsx
"use client";

import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import {
  type Customer,
  type CustomerDetail,
  fetchCustomerDetail,
  fetchCustomers,
  updateCustomer,
} from "@/lib/store";

export default function CustomersPage() {
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [searchName, setSearchName] = useState("");
  const [searchMobile, setSearchMobile] = useState("");
  const [selected, setSelected] = useState<CustomerDetail | null>(null);
  const [editId, setEditId] = useState<number | null>(null);
  const [editData, setEditData] = useState<Partial<Customer>>({});

  async function handleSearch() {
    const data = await fetchCustomers(searchName || undefined, searchMobile || undefined);
    setCustomers(data);
    setSelected(null);
    setEditId(null);
  }

  useEffect(() => {
    handleSearch();
  }, []);

  async function handleRowClick(c: Customer) {
    if (editId === c.id) return;
    const detail = await fetchCustomerDetail(c.id);
    setSelected(detail);
    setEditId(null);
  }

  function startEdit(c: Customer) {
    setEditId(c.id);
    setEditData({ name: c.name, mobile: c.mobile ?? "", address: c.address ?? "", credit_balance: c.credit_balance });
  }

  async function saveEdit() {
    if (editId == null) return;
    const updated = await updateCustomer(editId, editData);
    setCustomers((prev) => prev.map((c) => (c.id === editId ? updated : c)));
    setEditId(null);
    setEditData({});
  }

  return (
    <div className="p-6 space-y-4">
      <h1 className="text-xl font-semibold">고객 관리</h1>

      <div className="flex gap-2">
        <input
          type="text"
          placeholder="이름"
          value={searchName}
          onChange={(e) => setSearchName(e.target.value)}
          className="rounded border px-3 py-2 text-sm"
        />
        <input
          type="text"
          placeholder="연락처"
          value={searchMobile}
          onChange={(e) => setSearchMobile(e.target.value)}
          className="rounded border px-3 py-2 text-sm"
        />
        <Button onClick={handleSearch}>검색</Button>
      </div>

      <table className="w-full text-sm">
        <thead>
          <tr className="border-b text-left text-xs text-muted-foreground">
            <th className="pb-2 pr-4">이름</th>
            <th className="pb-2 pr-4">연락처</th>
            <th className="pb-2 pr-4">주소</th>
            <th className="pb-2 text-right">외상잔액</th>
            <th className="pb-2 w-20" />
          </tr>
        </thead>
        <tbody>
          {customers.map((c) => (
            <tr
              key={c.id}
              className="border-b cursor-pointer hover:bg-muted/50"
              onClick={() => handleRowClick(c)}
            >
              {editId === c.id ? (
                <>
                  <td className="py-2 pr-4">
                    <input className="w-full rounded border px-2 py-1 text-sm" value={editData.name ?? ""} onChange={(e) => setEditData({ ...editData, name: e.target.value })} />
                  </td>
                  <td className="py-2 pr-4">
                    <input className="w-full rounded border px-2 py-1 text-sm" value={editData.mobile ?? ""} onChange={(e) => setEditData({ ...editData, mobile: e.target.value })} />
                  </td>
                  <td className="py-2 pr-4">
                    <input className="w-full rounded border px-2 py-1 text-sm" value={editData.address ?? ""} onChange={(e) => setEditData({ ...editData, address: e.target.value })} />
                  </td>
                  <td className="py-2 text-right">
                    <input className="w-24 rounded border px-2 py-1 text-sm text-right" type="number" value={editData.credit_balance ?? 0} onChange={(e) => setEditData({ ...editData, credit_balance: Number(e.target.value) })} />
                  </td>
                  <td className="py-2 flex gap-1">
                    <Button size="sm" onClick={(e) => { e.stopPropagation(); saveEdit(); }}>저장</Button>
                    <Button size="sm" variant="ghost" onClick={(e) => { e.stopPropagation(); setEditId(null); }}>취소</Button>
                  </td>
                </>
              ) : (
                <>
                  <td className="py-2 pr-4 font-medium">{c.name}</td>
                  <td className="py-2 pr-4">{c.mobile}</td>
                  <td className="py-2 pr-4">{c.address}</td>
                  <td className="py-2 text-right">{c.credit_balance.toLocaleString()}원</td>
                  <td className="py-2">
                    <Button size="sm" variant="ghost" onClick={(e) => { e.stopPropagation(); startEdit(c); }}>수정</Button>
                  </td>
                </>
              )}
            </tr>
          ))}
        </tbody>
      </table>

      {customers.length === 0 && <p className="text-center text-sm text-muted-foreground">고객 데이터가 없습니다.</p>}

      {selected && (
        <div className="rounded-lg border p-4 space-y-2">
          <p className="text-sm font-medium">{selected.customer.name} 구매이력</p>
          {selected.orders.length === 0 ? (
            <p className="text-sm text-muted-foreground">구매이력이 없습니다.</p>
          ) : (
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b text-left text-xs text-muted-foreground">
                  <th className="pb-1 pr-4">날짜</th>
                  <th className="pb-1 pr-4">주문번호</th>
                  <th className="pb-1 text-right">금액</th>
                </tr>
              </thead>
              <tbody>
                {selected.orders.map((o, i) => (
                  <tr key={i} className="border-b last:border-0">
                    <td className="py-1 pr-4">{o.order_date}</td>
                    <td className="py-1 pr-4">{o.order_no}</td>
                    <td className="py-1 text-right">{o.total_amount.toLocaleString()}원</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}
    </div>
  );
}
```

- [ ] **Step 3: Enable 고객 관리 in sidebar**

`web/src/components/sidebar.tsx` 14행의 `{ href: "/customers", label: "고객 관리", icon: Users, enabled: false }` 에서 `enabled: false` → `enabled: true`.

- [ ] **Step 4: 브라우저에서 확인**

Run: `cd web && npm run dev`
`http://localhost:3000/customers` 접속, 고객 목록 표시/검색/수정 확인

- [ ] **Step 5: Commit**

```bash
git add web/src/lib/store.ts web/src/app/\(app\)/customers/page.tsx web/src/components/sidebar.tsx
git commit -m "feat: 고객 관리 페이지 (FE)"
```

---

### Task 7: 재고 관리 페이지

**Files:**
- Create: `web/src/app/(app)/inventory/page.tsx`
- Modify: `web/src/components/sidebar.tsx:15` (`enabled: false` → `true`)

**Interfaces:**
- Consumes: `web/src/lib/store.ts` (`fetchProducts`, `updateProduct`, `Product`)

- [ ] **Step 1: Create `web/src/app/(app)/inventory/page.tsx`**

```tsx
"use client";

import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { type Product, fetchProducts, updateProduct } from "@/lib/store";

export default function InventoryPage() {
  const [products, setProducts] = useState<Product[]>([]);
  const [searchName, setSearchName] = useState("");
  const [searchCategory, setSearchCategory] = useState("");
  const [editId, setEditId] = useState<number | null>(null);
  const [editData, setEditData] = useState<Partial<Product>>({});

  async function handleSearch() {
    const data = await fetchProducts(searchName || undefined, searchCategory || undefined);
    setProducts(data);
    setEditId(null);
  }

  useEffect(() => {
    handleSearch();
  }, []);

  function startEdit(p: Product) {
    setEditId(p.id);
    setEditData({
      product_name: p.product_name,
      category: p.category ?? "",
      unit: p.unit ?? "",
      unit_price: p.unit_price,
      stock_qty: p.stock_qty,
    });
  }

  async function saveEdit() {
    if (editId == null) return;
    const updated = await updateProduct(editId, editData);
    setProducts((prev) => prev.map((p) => (p.id === editId ? updated : p)));
    setEditId(null);
    setEditData({});
  }

  return (
    <div className="p-6 space-y-4">
      <h1 className="text-xl font-semibold">재고 관리</h1>

      <div className="flex gap-2">
        <input
          type="text"
          placeholder="품목명"
          value={searchName}
          onChange={(e) => setSearchName(e.target.value)}
          className="rounded border px-3 py-2 text-sm"
        />
        <select
          value={searchCategory}
          onChange={(e) => setSearchCategory(e.target.value)}
          className="rounded border px-3 py-2 text-sm"
        >
          <option value="">전체 분류</option>
          <option value="살균제">살균제</option>
          <option value="살충제">살충제</option>
          <option value="제초제">제초제</option>
          <option value="비료">비료</option>
          <option value="기타">기타</option>
        </select>
        <Button onClick={handleSearch}>검색</Button>
      </div>

      <table className="w-full text-sm">
        <thead>
          <tr className="border-b text-left text-xs text-muted-foreground">
            <th className="pb-2 pr-4">품목명</th>
            <th className="pb-2 pr-4">분류</th>
            <th className="pb-2 pr-4">단위</th>
            <th className="pb-2 pr-4 text-right">단가</th>
            <th className="pb-2 text-right">재고</th>
            <th className="pb-2 w-20" />
          </tr>
        </thead>
        <tbody>
          {products.map((p) => (
            <tr key={p.id} className={`border-b ${p.low_stock ? "text-destructive" : ""}`}>
              {editId === p.id ? (
                <>
                  <td className="py-2 pr-4">
                    <input className="w-full rounded border px-2 py-1 text-sm" value={editData.product_name ?? ""} onChange={(e) => setEditData({ ...editData, product_name: e.target.value })} />
                  </td>
                  <td className="py-2 pr-4">
                    <input className="w-full rounded border px-2 py-1 text-sm" value={editData.category ?? ""} onChange={(e) => setEditData({ ...editData, category: e.target.value })} />
                  </td>
                  <td className="py-2 pr-4">
                    <input className="w-20 rounded border px-2 py-1 text-sm" value={editData.unit ?? ""} onChange={(e) => setEditData({ ...editData, unit: e.target.value })} />
                  </td>
                  <td className="py-2 pr-4 text-right">
                    <input className="w-24 rounded border px-2 py-1 text-sm text-right" type="number" value={editData.unit_price ?? 0} onChange={(e) => setEditData({ ...editData, unit_price: Number(e.target.value) })} />
                  </td>
                  <td className="py-2 text-right">
                    <input className="w-20 rounded border px-2 py-1 text-sm text-right" type="number" value={editData.stock_qty ?? 0} onChange={(e) => setEditData({ ...editData, stock_qty: Number(e.target.value) })} />
                  </td>
                  <td className="py-2 flex gap-1">
                    <Button size="sm" onClick={saveEdit}>저장</Button>
                    <Button size="sm" variant="ghost" onClick={() => setEditId(null)}>취소</Button>
                  </td>
                </>
              ) : (
                <>
                  <td className="py-2 pr-4 font-medium">{p.product_name}</td>
                  <td className="py-2 pr-4">{p.category}</td>
                  <td className="py-2 pr-4">{p.unit}</td>
                  <td className="py-2 pr-4 text-right">{p.unit_price.toLocaleString()}원</td>
                  <td className="py-2 text-right font-medium">
                    {p.stock_qty}{p.unit}
                    {p.low_stock && <span className="ml-1 text-xs">⚠</span>}
                  </td>
                  <td className="py-2">
                    <Button size="sm" variant="ghost" onClick={() => startEdit(p)}>수정</Button>
                  </td>
                </>
              )}
            </tr>
          ))}
        </tbody>
      </table>

      {products.length === 0 && <p className="text-center text-sm text-muted-foreground">품목 데이터가 없습니다.</p>}
    </div>
  );
}
```

- [ ] **Step 2: Enable 재고 관리 in sidebar**

`web/src/components/sidebar.tsx` 15행의 `enabled: false` → `enabled: true`.

- [ ] **Step 3: 브라우저에서 확인**

`http://localhost:3000/inventory` 접속, 재고 목록/필터/수정 확인

- [ ] **Step 4: Commit**

```bash
git add web/src/app/\(app\)/inventory/page.tsx web/src/components/sidebar.tsx
git commit -m "feat: 재고 관리 페이지 (FE)"
```

---

### Task 8: 매출장 페이지

**Files:**
- Create: `web/src/app/(app)/sales/page.tsx`
- Modify: `web/src/components/sidebar.tsx:16` (`enabled: false` → `true`)

**Interfaces:**
- Consumes: `web/src/lib/store.ts` (`fetchSalesSummary`, `fetchOrders`, `fetchOrderDetail`, `updateOrder`, `deleteOrder`, `SalesSummary`, `Order`)

- [ ] **Step 1: Create `web/src/app/(app)/sales/page.tsx`**

```tsx
"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import {
  type Order,
  type SalesSummary,
  deleteOrder,
  fetchOrderDetail,
  fetchOrders,
  fetchSalesSummary,
  updateOrder,
} from "@/lib/store";

export default function SalesPage() {
  const today = new Date().toISOString().slice(0, 10);
  const monthAgo = new Date(Date.now() - 30 * 86400000).toISOString().slice(0, 10);

  const [startDate, setStartDate] = useState(monthAgo);
  const [endDate, setEndDate] = useState(today);
  const [groupBy, setGroupBy] = useState<"day" | "month">("day");
  const [summary, setSummary] = useState<SalesSummary[]>([]);
  const [orders, setOrders] = useState<Order[]>([]);
  const [expandedPeriod, setExpandedPeriod] = useState<string | null>(null);
  const [editId, setEditId] = useState<number | null>(null);
  const [editData, setEditData] = useState<Record<string, unknown>>({});

  async function handleSearch() {
    const data = await fetchSalesSummary(startDate, endDate, groupBy);
    setSummary(data);
    setOrders([]);
    setExpandedPeriod(null);
  }

  async function handlePeriodClick(period: string) {
    if (expandedPeriod === period) {
      setExpandedPeriod(null);
      setOrders([]);
      return;
    }
    let sd = period;
    let ed = period;
    if (groupBy === "month") {
      sd = `${period}-01`;
      const [y, m] = period.split("-").map(Number);
      const lastDay = new Date(y, m, 0).getDate();
      ed = `${period}-${String(lastDay).padStart(2, "0")}`;
    }
    const data = await fetchOrders(sd, ed);
    setOrders(data);
    setExpandedPeriod(period);
    setEditId(null);
  }

  async function handleSaveOrder() {
    if (editId == null) return;
    const updated = await updateOrder(editId, editData);
    setOrders((prev) => prev.map((o) => (o.id === editId ? updated : o)));
    setEditId(null);
    setEditData({});
  }

  async function handleDeleteOrder(id: number) {
    if (!confirm("이 주문을 삭제하시겠습니까?")) return;
    await deleteOrder(id);
    setOrders((prev) => prev.filter((o) => o.id !== id));
  }

  return (
    <div className="p-6 space-y-4">
      <h1 className="text-xl font-semibold">매출장</h1>

      <div className="flex gap-2 items-center">
        <input type="date" value={startDate} onChange={(e) => setStartDate(e.target.value)} className="rounded border px-3 py-2 text-sm" />
        <span className="text-sm text-muted-foreground">~</span>
        <input type="date" value={endDate} onChange={(e) => setEndDate(e.target.value)} className="rounded border px-3 py-2 text-sm" />
        <div className="flex rounded border overflow-hidden text-sm">
          <button className={`px-3 py-2 ${groupBy === "day" ? "bg-primary text-primary-foreground" : ""}`} onClick={() => setGroupBy("day")}>일별</button>
          <button className={`px-3 py-2 ${groupBy === "month" ? "bg-primary text-primary-foreground" : ""}`} onClick={() => setGroupBy("month")}>월별</button>
        </div>
        <Button onClick={handleSearch}>조회</Button>
      </div>

      <table className="w-full text-sm">
        <thead>
          <tr className="border-b text-left text-xs text-muted-foreground">
            <th className="pb-2 pr-4">기간</th>
            <th className="pb-2 pr-4 text-right">건수</th>
            <th className="pb-2 text-right">합계</th>
          </tr>
        </thead>
        <tbody>
          {summary.map((s) => (
            <tr key={s.period} className="border-b cursor-pointer hover:bg-muted/50" onClick={() => handlePeriodClick(s.period)}>
              <td className="py-2 pr-4">{s.period}</td>
              <td className="py-2 pr-4 text-right">{s.order_count}건</td>
              <td className="py-2 text-right">{s.total_amount.toLocaleString()}원</td>
            </tr>
          ))}
        </tbody>
      </table>

      {summary.length === 0 && <p className="text-center text-sm text-muted-foreground">매출 데이터가 없습니다.</p>}

      {expandedPeriod && orders.length > 0 && (
        <div className="rounded-lg border p-4 space-y-2">
          <p className="text-sm font-medium">{expandedPeriod} 주문 목록</p>
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b text-left text-xs text-muted-foreground">
                <th className="pb-1 pr-4">주문번호</th>
                <th className="pb-1 pr-4">고객</th>
                <th className="pb-1 pr-4 text-right">금액</th>
                <th className="pb-1 w-28" />
              </tr>
            </thead>
            <tbody>
              {orders.map((o) => (
                <tr key={o.id} className="border-b last:border-0">
                  {editId === o.id ? (
                    <>
                      <td className="py-1 pr-4">{o.order_no}</td>
                      <td className="py-1 pr-4">{o.customer_name ?? "-"}</td>
                      <td className="py-1 pr-4 text-right">
                        <input className="w-24 rounded border px-2 py-1 text-sm text-right" type="number" value={(editData.total_amount as number) ?? 0} onChange={(e) => setEditData({ ...editData, total_amount: Number(e.target.value) })} />
                      </td>
                      <td className="py-1 flex gap-1">
                        <Button size="sm" onClick={handleSaveOrder}>저장</Button>
                        <Button size="sm" variant="ghost" onClick={() => setEditId(null)}>취소</Button>
                      </td>
                    </>
                  ) : (
                    <>
                      <td className="py-1 pr-4">{o.order_no}</td>
                      <td className="py-1 pr-4">{o.customer_name ?? "-"}</td>
                      <td className="py-1 pr-4 text-right">{o.total_amount.toLocaleString()}원</td>
                      <td className="py-1 flex gap-1">
                        <Button size="sm" variant="ghost" onClick={() => { setEditId(o.id); setEditData({ total_amount: o.total_amount }); }}>수정</Button>
                        <Button size="sm" variant="ghost" className="text-destructive" onClick={() => handleDeleteOrder(o.id)}>삭제</Button>
                      </td>
                    </>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
```

- [ ] **Step 2: Enable 매출장 in sidebar**

`web/src/components/sidebar.tsx` 16행의 `enabled: false` → `enabled: true`.

- [ ] **Step 3: 브라우저에서 확인**

`http://localhost:3000/sales` 접속, 매출 집계/주문 목록/수정/삭제 확인

- [ ] **Step 4: Commit**

```bash
git add web/src/app/\(app\)/sales/page.tsx web/src/components/sidebar.tsx
git commit -m "feat: 매출장 페이지 (FE)"
```

---

### Task 9: 대시보드 페이지 (recharts)

**Files:**
- Modify: `web/package.json` (recharts 추가)
- Create: `web/src/app/(app)/dashboard/page.tsx`
- Modify: `web/src/components/sidebar.tsx:13` (`enabled: false` → `true`)

**Interfaces:**
- Consumes: `web/src/lib/store.ts` (`fetchDashboard`, `Dashboard`), `recharts` (`BarChart`, `PieChart`, `Bar`, `Pie`, `XAxis`, `YAxis`, `Tooltip`, `Cell`, `ResponsiveContainer`)

- [ ] **Step 1: Install recharts**

Run: `cd web && npm install recharts`

- [ ] **Step 2: Create `web/src/app/(app)/dashboard/page.tsx`**

```tsx
"use client";

import { useEffect, useState } from "react";
import { Bar, BarChart, Cell, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { type Dashboard, fetchDashboard } from "@/lib/store";

const COLORS = ["#2563eb", "#16a34a", "#ea580c", "#9333ea", "#dc2626", "#0891b2"];

export default function DashboardPage() {
  const [data, setData] = useState<Dashboard | null>(null);

  useEffect(() => {
    fetchDashboard().then(setData).catch(() => {});
  }, []);

  if (!data) return <div className="p-6 text-sm text-muted-foreground">로딩 중...</div>;

  return (
    <div className="p-6 space-y-6">
      <h1 className="text-xl font-semibold">대시보드</h1>

      {/* KPI 카드 */}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <KpiCard label="오늘 매출" value={`${data.today_sales.toLocaleString()}원`} />
        <KpiCard label="오늘 주문" value={`${data.today_orders}건`} />
        <KpiCard label="저재고 품목" value={`${data.low_stock_count}개`} alert={data.low_stock_count > 0} />
        <KpiCard label="총 고객" value={`${data.total_customers}명`} />
      </div>

      {/* 차트 */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* 매출 추이 */}
        <div className="rounded-lg border p-4">
          <p className="mb-4 text-sm font-medium">최근 7일 매출 추이</p>
          {data.daily_sales.length > 0 ? (
            <ResponsiveContainer width="100%" height={250}>
              <BarChart data={data.daily_sales}>
                <XAxis dataKey="date" tick={{ fontSize: 12 }} tickFormatter={(v: string) => v.slice(5)} />
                <YAxis tick={{ fontSize: 12 }} tickFormatter={(v: number) => `${(v / 10000).toFixed(0)}만`} />
                <Tooltip formatter={(v: number) => `${v.toLocaleString()}원`} />
                <Bar dataKey="amount" fill="#2563eb" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <p className="text-sm text-muted-foreground">데이터 없음</p>
          )}
        </div>

        {/* 카테고리별 매출 */}
        <div className="rounded-lg border p-4">
          <p className="mb-4 text-sm font-medium">카테고리별 매출 비율</p>
          {data.category_sales.length > 0 ? (
            <ResponsiveContainer width="100%" height={250}>
              <PieChart>
                <Pie data={data.category_sales} dataKey="amount" nameKey="category" cx="50%" cy="50%" outerRadius={80} label={({ category, percent }: { category: string; percent: number }) => `${category} ${(percent * 100).toFixed(0)}%`}>
                  {data.category_sales.map((_, i) => (
                    <Cell key={i} fill={COLORS[i % COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip formatter={(v: number) => `${v.toLocaleString()}원`} />
              </PieChart>
            </ResponsiveContainer>
          ) : (
            <p className="text-sm text-muted-foreground">데이터 없음</p>
          )}
        </div>

        {/* 저재고 현황 */}
        <div className="rounded-lg border p-4 lg:col-span-2">
          <p className="mb-4 text-sm font-medium">저재고 현황</p>
          {data.low_stock_items.length > 0 ? (
            <ResponsiveContainer width="100%" height={Math.max(150, data.low_stock_items.length * 40)}>
              <BarChart data={data.low_stock_items} layout="vertical">
                <XAxis type="number" tick={{ fontSize: 12 }} />
                <YAxis dataKey="name" type="category" tick={{ fontSize: 12 }} width={120} />
                <Tooltip formatter={(v: number, _: string, props: { payload: { unit: string } }) => `${v}${props.payload.unit}`} />
                <Bar dataKey="qty" fill="#dc2626" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <p className="text-sm text-muted-foreground">저재고 품목 없음</p>
          )}
        </div>
      </div>
    </div>
  );
}

function KpiCard({ label, value, alert }: { label: string; value: string; alert?: boolean }) {
  return (
    <div className={`rounded-lg border p-4 ${alert ? "border-destructive/50 bg-destructive/5" : ""}`}>
      <p className="text-xs text-muted-foreground">{label}</p>
      <p className="mt-1 text-2xl font-bold">{value}</p>
    </div>
  );
}
```

- [ ] **Step 3: Enable 대시보드 in sidebar**

`web/src/components/sidebar.tsx` 13행의 `enabled: false` → `enabled: true`.

- [ ] **Step 4: 브라우저에서 확인**

`http://localhost:3000/dashboard` 접속, KPI 카드 + 3개 차트 확인

- [ ] **Step 5: Commit**

```bash
git add web/package.json web/package-lock.json web/src/app/\(app\)/dashboard/page.tsx web/src/components/sidebar.tsx
git commit -m "feat: 대시보드 페이지 (KPI 카드 + recharts 차트)"
```
