# Phase 3: 데이터 연동 (Win-Win Pro) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Win-Win Pro POS 데이터(고객, 품목/재고, 매출)를 Crop-Dock에 통합하고, LLM이 해당 데이터를 조회할 수 있는 DB Tool 4종을 추가한다.

**Architecture:** Win-Win Pro 데이터는 Crop-Dock DB에 임포트 테이블(customers, products, sales_orders, sales_order_details)로 저장한다. 각 Tool은 현재 사용자의 store_id 범위 내에서만 쿼리한다. Tool에 DB 세션을 제공하기 위해 `execute_tool`에 context(store_id)를 전달하는 패턴을 도입한다.

**Tech Stack:** SQLAlchemy 2.0 async, pytest (mock transport), Pydantic v2

## Global Constraints

- Python 3.11+, async everywhere
- SQLAlchemy 2.0 `mapped_column` 스타일
- 의존성 버전 핀: `langfuse==2.*`, `sse-starlette==2.*` 등 major 단위
- YAGNI — Phase 3 범위만 구현
- 모든 DB Tool은 `store_id` 스코프로 제한 (다른 매장 데이터 접근 불가)
- 기존 파일 패턴(모델, 스키마, 라우터, 테스트) 준수

---

### Task 1: Win-Win Pro 임포트 모델 + 시드 데이터

**Files:**
- Create: `api/app/models/customer.py`
- Create: `api/app/models/product.py`
- Create: `api/app/models/sales_order.py`
- Modify: `api/app/models/__init__.py` — 새 모델 임포트 추가
- Modify: `api/alembic/env.py` — 새 모델 임포트 추가
- Modify: `api/app/seed.py` — Win-Win Pro 샘플 데이터 추가

**Interfaces:**
- Consumes: `Base` from `api/app/database.py`, `Store` from `api/app/models/store.py`
- Produces:
  - `Customer` 모델 (id, store_id FK, customer_code, name, mobile, address, credit_balance, synced_at)
  - `Product` 모델 (id, store_id FK, product_code, product_name, category, unit, unit_price, stock_qty, pls_reg_no, synced_at)
  - `SalesOrder` 모델 (id, store_id FK, order_no, customer_id FK, order_date, total_amount, synced_at)
  - `SalesOrderDetail` 모델 (id, sales_order_id FK, product_id FK, qty, unit_price, amount)

- [ ] **Step 1: api/app/models/customer.py 작성**

```python
from datetime import datetime

from sqlalchemy import BigInteger, ForeignKey, Numeric, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Customer(Base):
    __tablename__ = "customers"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    store_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("stores.id"), nullable=False)
    customer_code: Mapped[str] = mapped_column(String(20), nullable=False)
    name: Mapped[str] = mapped_column(String(50), nullable=False)
    mobile: Mapped[str | None] = mapped_column(String(20))
    address: Mapped[str | None] = mapped_column(String(200))
    credit_balance: Mapped[int] = mapped_column(Numeric(12, 0), default=0)
    synced_at: Mapped[datetime] = mapped_column(server_default=func.now())
```

- [ ] **Step 2: api/app/models/product.py 작성**

```python
from datetime import datetime

from sqlalchemy import BigInteger, ForeignKey, Integer, Numeric, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Product(Base):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    store_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("stores.id"), nullable=False)
    product_code: Mapped[str] = mapped_column(String(20), nullable=False)
    product_name: Mapped[str] = mapped_column(String(100), nullable=False)
    category: Mapped[str | None] = mapped_column(String(50))
    unit: Mapped[str | None] = mapped_column(String(20))
    unit_price: Mapped[int] = mapped_column(Numeric(12, 0), default=0)
    stock_qty: Mapped[int] = mapped_column(Integer, default=0)
    pls_reg_no: Mapped[str | None] = mapped_column(String(30))
    synced_at: Mapped[datetime] = mapped_column(server_default=func.now())
```

- [ ] **Step 3: api/app/models/sales_order.py 작성**

```python
from datetime import date, datetime

from sqlalchemy import BigInteger, Date, ForeignKey, Numeric, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class SalesOrder(Base):
    __tablename__ = "sales_orders"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    store_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("stores.id"), nullable=False)
    order_no: Mapped[str] = mapped_column(String(30), nullable=False)
    customer_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("customers.id"))
    order_date: Mapped[date] = mapped_column(Date, nullable=False)
    total_amount: Mapped[int] = mapped_column(Numeric(12, 0), default=0)
    synced_at: Mapped[datetime] = mapped_column(server_default=func.now())

    details: Mapped[list["SalesOrderDetail"]] = relationship(back_populates="order")  # noqa: F821
    customer: Mapped["Customer"] = relationship()  # noqa: F821


class SalesOrderDetail(Base):
    __tablename__ = "sales_order_details"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    sales_order_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("sales_orders.id"), nullable=False)
    product_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("products.id"), nullable=False)
    qty: Mapped[int] = mapped_column(Numeric(10, 0), nullable=False)
    unit_price: Mapped[int] = mapped_column(Numeric(12, 0), nullable=False)
    amount: Mapped[int] = mapped_column(Numeric(12, 0), nullable=False)

    order: Mapped["SalesOrder"] = relationship(back_populates="details")
    product: Mapped["Product"] = relationship()  # noqa: F821
```

- [ ] **Step 4: api/app/models/__init__.py 수정**

```python
from app.models.conversation import Conversation
from app.models.customer import Customer
from app.models.message import Message
from app.models.product import Product
from app.models.sales_order import SalesOrder, SalesOrderDetail
from app.models.store import Store
from app.models.user import User

__all__ = ["Conversation", "Customer", "Message", "Product", "SalesOrder", "SalesOrderDetail", "Store", "User"]
```

- [ ] **Step 5: api/alembic/env.py에 새 모델 임포트 추가**

기존 임포트 라인을 수정:

```python
from app.models import Conversation, Customer, Message, Product, SalesOrder, SalesOrderDetail, Store, User  # noqa: F401
```

- [ ] **Step 6: api/app/seed.py에 샘플 데이터 추가**

기존 `seed()` 함수에 Win-Win Pro 샘플 데이터를 추가한다. `await db.commit()` 전에 삽입:

```python
import asyncio
from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import async_session, engine, Base
from app.models.customer import Customer
from app.models.product import Product
from app.models.sales_order import SalesOrder, SalesOrderDetail
from app.models.store import Store
from app.models.user import User
from app.services.auth import hash_password


async def seed():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with async_session() as db:
        db: AsyncSession
        result = await db.execute(select(Store).where(Store.store_code == "STORE001"))
        if result.scalar_one_or_none() is not None:
            print("시드 데이터가 이미 존재합니다.")
            return

        store = Store(store_code="STORE001", store_name="테스트 농약사", owner_name="홍길동", phone="063-123-4567", address="전북 전주시 덕진구")
        db.add(store)
        await db.flush()

        admin = User(store_id=store.id, username="admin", password_hash=hash_password("admin123"), name="관리자", role="owner")
        staff = User(store_id=store.id, username="staff1", password_hash=hash_password("staff123"), name="직원1", role="staff")
        db.add_all([admin, staff])
        await db.flush()

        # 고객 데이터
        c1 = Customer(store_id=store.id, customer_code="C001", name="김농부", mobile="010-1234-5678", address="전북 익산시", credit_balance=50000)
        c2 = Customer(store_id=store.id, customer_code="C002", name="이과수", mobile="010-9876-5432", address="전북 김제시", credit_balance=0)
        c3 = Customer(store_id=store.id, customer_code="C003", name="박벼농", mobile="010-5555-1234", address="전북 완주군", credit_balance=120000)
        db.add_all([c1, c2, c3])
        await db.flush()

        # 품목 데이터
        p1 = Product(store_id=store.id, product_code="P001", product_name="메프로닐 수화제", category="살균제", unit="봉", unit_price=15000, stock_qty=25, pls_reg_no="PLS-001")
        p2 = Product(store_id=store.id, product_code="P002", product_name="트리사이클라졸 수화제", category="살균제", unit="봉", unit_price=12000, stock_qty=30, pls_reg_no="PLS-002")
        p3 = Product(store_id=store.id, product_code="P003", product_name="이미다클로프리드 분산성액제", category="살충제", unit="병", unit_price=25000, stock_qty=5, pls_reg_no="PLS-003")
        p4 = Product(store_id=store.id, product_code="P004", product_name="글리포세이트 액제", category="제초제", unit="통", unit_price=8000, stock_qty=50)
        p5 = Product(store_id=store.id, product_code="P005", product_name="클로르피리포스 유제", category="살충제", unit="병", unit_price=18000, stock_qty=0)
        db.add_all([p1, p2, p3, p4, p5])
        await db.flush()

        # 매출 데이터
        so1 = SalesOrder(store_id=store.id, order_no="SO-2025-001", customer_id=c1.id, order_date=date(2025, 6, 15), total_amount=42000)
        so2 = SalesOrder(store_id=store.id, order_no="SO-2025-002", customer_id=c1.id, order_date=date(2025, 7, 3), total_amount=25000)
        so3 = SalesOrder(store_id=store.id, order_no="SO-2025-003", customer_id=c2.id, order_date=date(2025, 7, 10), total_amount=30000)
        so4 = SalesOrder(store_id=store.id, order_no="SO-2025-004", customer_id=c3.id, order_date=date(2025, 7, 20), total_amount=15000)
        db.add_all([so1, so2, so3, so4])
        await db.flush()

        # 매출 상세
        db.add_all([
            SalesOrderDetail(sales_order_id=so1.id, product_id=p1.id, qty=2, unit_price=15000, amount=30000),
            SalesOrderDetail(sales_order_id=so1.id, product_id=p2.id, qty=1, unit_price=12000, amount=12000),
            SalesOrderDetail(sales_order_id=so2.id, product_id=p3.id, qty=1, unit_price=25000, amount=25000),
            SalesOrderDetail(sales_order_id=so3.id, product_id=p1.id, qty=2, unit_price=15000, amount=30000),
            SalesOrderDetail(sales_order_id=so4.id, product_id=p2.id, qty=1, unit_price=12000, amount=12000),
            SalesOrderDetail(sales_order_id=so4.id, product_id=p4.id, qty=1, unit_price=8000, amount=8000),
        ])
        # 위 데이터에서 so4.total_amount는 12000+8000=20000이 정확하지만 헤더에 15000으로 넣어 불일치를 의도적으로 남기지 않음
        so4.total_amount = 20000
        await db.commit()
        print("시드 데이터 생성 완료: STORE001 / admin:admin123 / staff1:staff123")
        print("  고객 3명, 품목 5종, 매출 4건 추가")


if __name__ == "__main__":
    asyncio.run(seed())
```

- [ ] **Step 7: Python 구문 검증**

Run: `cd api && python3 -c "from app.models import Customer, Product, SalesOrder, SalesOrderDetail; print('OK')"`
Expected: `OK`

- [ ] **Step 8: 커밋**

```bash
git add api/app/models/ api/alembic/env.py api/app/seed.py
git commit -m "feat: Win-Win Pro 임포트 모델 (Customer, Product, SalesOrder) + 시드 데이터"
```

---

### Task 2: Tool 컨텍스트 전달 + DB Tool 구현 (search_customer, get_customer_sales, get_sales_summary, get_inventory)

**Files:**
- Create: `api/app/tools/store_data.py`
- Modify: `api/app/tools/registry.py` — 새 Tool 등록 + `execute_tool` 시그니처에 store_id 추가
- Modify: `api/app/services/chat.py` — `execute_tool` 호출 시 store_id 전달
- Create: `api/tests/test_store_data_tool.py`

**Interfaces:**
- Consumes:
  - `Customer`, `Product`, `SalesOrder`, `SalesOrderDetail` from `api/app/models/`
  - `async_session` from `api/app/database.py`
- Produces:
  - `async def search_customer(store_id: int, name: str | None = None, mobile: str | None = None) -> list[dict]`
  - `async def get_customer_sales(store_id: int, customer_code: str, start_date: str | None = None, end_date: str | None = None) -> dict`
  - `async def get_sales_summary(store_id: int, start_date: str, end_date: str, group_by: str = "day") -> list[dict]`
  - `async def get_inventory(store_id: int, product_name: str | None = None, category: str | None = None) -> list[dict]`
  - `execute_tool(name, arguments, store_id=None)` — 기존 시그니처에 store_id 추가

- [ ] **Step 1: api/app/tools/store_data.py 작성**

```python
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
```

- [ ] **Step 2: api/app/tools/registry.py 수정 — 새 Tool 등록 + store_id 전달**

```python
import json

from app.tools.pesticide import get_pesticide_detail, search_pesticide
from app.tools.store_data import get_customer_sales, get_inventory, get_sales_summary, search_customer

TOOL_DEFINITIONS: list[dict] = [
    {
        "type": "function",
        "function": {
            "name": "search_pesticide",
            "description": "농진청 등록 농약 목록을 조건(작물명, 병해충명, 품목명, 회사명)으로 검색합니다. 모든 파라미터는 선택입니다.",
            "parameters": {
                "type": "object",
                "properties": {
                    "cropName": {"type": "string", "description": "작물명 (예: 벼, 사과, 고추)"},
                    "diseaseWeedName": {"type": "string", "description": "적용 병해충명 (예: 도열병, 탄저병)"},
                    "pestiKorName": {"type": "string", "description": "농약 품목명 (예: 메프로닐)"},
                    "compName": {"type": "string", "description": "제조/수입 회사명"},
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_pesticide_detail",
            "description": "농약 상세정보(독성, 희석배수, 안전사용기준)를 조회합니다. search_pesticide 결과의 pestiCode와 diseaseUseSeq를 사용합니다.",
            "parameters": {
                "type": "object",
                "properties": {
                    "pestiCode": {"type": "string", "description": "농약 품목 조회키 (search_pesticide 결과에서 획득)"},
                    "diseaseUseSeq": {"type": "string", "description": "병해충 상세 조회키 (search_pesticide 결과에서 획득)"},
                },
                "required": ["pestiCode", "diseaseUseSeq"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_customer",
            "description": "매장 고객을 이름 또는 연락처로 검색합니다.",
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "고객 이름 (부분 일치)"},
                    "mobile": {"type": "string", "description": "연락처 (부분 일치)"},
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_customer_sales",
            "description": "특정 고객의 구매 이력과 외상 현황을 조회합니다. search_customer 결과의 customer_code를 사용합니다.",
            "parameters": {
                "type": "object",
                "properties": {
                    "customer_code": {"type": "string", "description": "고객 코드 (search_customer 결과에서 획득)"},
                    "start_date": {"type": "string", "description": "조회 시작일 (YYYY-MM-DD, 선택)"},
                    "end_date": {"type": "string", "description": "조회 종료일 (YYYY-MM-DD, 선택)"},
                },
                "required": ["customer_code"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_sales_summary",
            "description": "기간별 매출 요약을 조회합니다. 일별(day) 또는 월별(month)로 그룹화할 수 있습니다.",
            "parameters": {
                "type": "object",
                "properties": {
                    "start_date": {"type": "string", "description": "조회 시작일 (YYYY-MM-DD)"},
                    "end_date": {"type": "string", "description": "조회 종료일 (YYYY-MM-DD)"},
                    "group_by": {"type": "string", "enum": ["day", "month"], "description": "그룹화 단위 (기본: day)"},
                },
                "required": ["start_date", "end_date"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_inventory",
            "description": "매장 재고 현황을 조회합니다. 재고 부족(5개 이하) 품목을 경고 표시합니다.",
            "parameters": {
                "type": "object",
                "properties": {
                    "product_name": {"type": "string", "description": "품목명 (부분 일치, 선택)"},
                    "category": {"type": "string", "description": "분류 (살균제, 살충제, 제초제 등, 선택)"},
                },
                "required": [],
            },
        },
    },
]

# store_id가 필요한 Tool 목록
_STORE_TOOLS = {"search_customer", "get_customer_sales", "get_sales_summary", "get_inventory"}

_TOOL_MAP = {
    "search_pesticide": search_pesticide,
    "get_pesticide_detail": get_pesticide_detail,
    "search_customer": search_customer,
    "get_customer_sales": get_customer_sales,
    "get_sales_summary": get_sales_summary,
    "get_inventory": get_inventory,
}


async def execute_tool(name: str, arguments: dict, store_id: int | None = None) -> str:
    """Tool 이름과 인자를 받아 실행하고, 결과를 JSON 문자열로 반환."""
    func = _TOOL_MAP.get(name)
    if func is None:
        return json.dumps({"error": f"알 수 없는 Tool: {name}"}, ensure_ascii=False)
    try:
        if name in _STORE_TOOLS and store_id is not None:
            result = await func(store_id=store_id, **arguments)
        else:
            result = await func(**arguments)
        return json.dumps(result, ensure_ascii=False, default=str)
    except Exception as e:
        return json.dumps({"error": str(e)}, ensure_ascii=False)
```

- [ ] **Step 3: api/app/services/chat.py 수정 — execute_tool에 store_id 전달**

`handle_chat_message` 함수의 Tool 실행 부분에서 `execute_tool` 호출 시 `store_id`를 전달한다. 변경 대상은 `result_str = await execute_tool(func_name, arguments)` 한 줄:

```python
            result_str = await execute_tool(func_name, arguments, store_id=user.store_id)
```

- [ ] **Step 4: api/tests/test_store_data_tool.py 작성**

```python
import asyncio
from datetime import date

import pytest
from sqlalchemy import select

from app.database import async_session, engine, Base
from app.models.customer import Customer
from app.models.product import Product
from app.models.sales_order import SalesOrder, SalesOrderDetail
from app.models.store import Store
from app.tools.store_data import get_customer_sales, get_inventory, get_sales_summary, search_customer


@pytest.fixture(scope="module")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(scope="module", autouse=True)
async def setup_db():
    """테스트용 DB 초기화 + 시드."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with async_session() as db:
        # 기존 데이터 확인
        result = await db.execute(select(Store).where(Store.store_code == "TEST_STORE"))
        if result.scalar_one_or_none():
            return

        store = Store(store_code="TEST_STORE", store_name="테스트매장")
        db.add(store)
        await db.flush()

        c1 = Customer(store_id=store.id, customer_code="TC001", name="테스트고객", mobile="010-1111-2222", credit_balance=30000)
        db.add(c1)
        await db.flush()

        p1 = Product(store_id=store.id, product_code="TP001", product_name="테스트살균제", category="살균제", unit="봉", unit_price=10000, stock_qty=20)
        p2 = Product(store_id=store.id, product_code="TP002", product_name="테스트살충제", category="살충제", unit="병", unit_price=20000, stock_qty=3)
        db.add_all([p1, p2])
        await db.flush()

        so1 = SalesOrder(store_id=store.id, order_no="TSO-001", customer_id=c1.id, order_date=date(2025, 7, 1), total_amount=30000)
        db.add(so1)
        await db.flush()

        db.add(SalesOrderDetail(sales_order_id=so1.id, product_id=p1.id, qty=2, unit_price=10000, amount=20000))
        db.add(SalesOrderDetail(sales_order_id=so1.id, product_id=p2.id, qty=1, unit_price=20000, amount=10000))
        await db.commit()

    yield

    # cleanup은 생략 — 테스트 DB에서 실행


async def _get_store_id() -> int:
    async with async_session() as db:
        result = await db.execute(select(Store.id).where(Store.store_code == "TEST_STORE"))
        return result.scalar_one()


@pytest.mark.asyncio
async def test_search_customer_by_name():
    store_id = await _get_store_id()
    results = await search_customer(store_id, name="테스트")
    assert len(results) >= 1
    assert results[0]["name"] == "테스트고객"
    assert results[0]["customer_code"] == "TC001"


@pytest.mark.asyncio
async def test_search_customer_by_mobile():
    store_id = await _get_store_id()
    results = await search_customer(store_id, mobile="1111")
    assert len(results) >= 1
    assert results[0]["mobile"] == "010-1111-2222"


@pytest.mark.asyncio
async def test_get_customer_sales():
    store_id = await _get_store_id()
    result = await get_customer_sales(store_id, customer_code="TC001")
    assert "error" not in result
    assert result["customer"]["name"] == "테스트고객"
    assert result["customer"]["credit_balance"] == 30000
    assert result["total_orders"] >= 1
    assert len(result["orders"][0]["items"]) == 2


@pytest.mark.asyncio
async def test_get_customer_sales_not_found():
    store_id = await _get_store_id()
    result = await get_customer_sales(store_id, customer_code="NOTEXIST")
    assert "error" in result


@pytest.mark.asyncio
async def test_get_inventory():
    store_id = await _get_store_id()
    results = await get_inventory(store_id)
    assert len(results) >= 2
    # stock_qty asc 정렬이므로 재고 적은 것이 먼저
    low_stock_items = [r for r in results if r["low_stock"]]
    assert len(low_stock_items) >= 1  # stock_qty=3인 살충제


@pytest.mark.asyncio
async def test_get_inventory_by_category():
    store_id = await _get_store_id()
    results = await get_inventory(store_id, category="살균제")
    assert len(results) >= 1
    assert all(r["category"] == "살균제" for r in results)


@pytest.mark.asyncio
async def test_get_sales_summary():
    store_id = await _get_store_id()
    results = await get_sales_summary(store_id, start_date="2025-01-01", end_date="2025-12-31")
    assert len(results) >= 1
    assert results[0]["order_count"] >= 1
    assert results[0]["total_amount"] > 0
```

- [ ] **Step 5: 테스트 실행**

Run: `cd api && python3 -c "from app.tools.registry import TOOL_DEFINITIONS, execute_tool; print(f'{len(TOOL_DEFINITIONS)} tools OK')"`
Expected: `6 tools OK`

- [ ] **Step 6: 커밋**

```bash
git add api/app/tools/ api/app/services/chat.py api/tests/test_store_data_tool.py
git commit -m "feat: DB Tool 4종 (search_customer, get_customer_sales, get_sales_summary, get_inventory)"
```

---

### Task 3: Tool 결과 카드 UI

**Files:**
- Create: `web/src/components/tool-result-card.tsx`
- Modify: `web/src/app/(app)/chat/[conversationId]/page.tsx` — tool 이벤트 처리 + 카드 표시

**Interfaces:**
- Consumes:
  - `sendMessageSSE` onToolCall/onToolResult 콜백 from `web/src/lib/chat.ts`
- Produces:
  - `ToolResultCard` 컴포넌트: Tool 결과를 구조화된 카드/표로 표시
  - 대화 페이지에서 Tool 이벤트를 수신하고 카드를 인라인 표시

- [ ] **Step 1: web/src/components/tool-result-card.tsx 작성**

```tsx
"use client";

interface ToolResultCardProps {
  toolName: string;
  result: unknown;
}

export function ToolResultCard({ toolName, result }: ToolResultCardProps) {
  if (!result || typeof result !== "object") return null;

  // 에러 결과 처리
  if ("error" in (result as Record<string, unknown>)) {
    return (
      <div className="rounded-lg border border-destructive/30 bg-destructive/5 px-4 py-3 text-sm text-destructive">
        <p className="font-medium">오류</p>
        <p>{String((result as Record<string, unknown>).error)}</p>
      </div>
    );
  }

  if (toolName === "search_customer") {
    return <CustomerListCard data={result as Record<string, unknown>[]} />;
  }
  if (toolName === "get_customer_sales") {
    return <CustomerSalesCard data={result as Record<string, unknown>} />;
  }
  if (toolName === "get_sales_summary") {
    return <SalesSummaryCard data={result as Record<string, unknown>[]} />;
  }
  if (toolName === "get_inventory") {
    return <InventoryCard data={result as Record<string, unknown>[]} />;
  }
  if (toolName === "search_pesticide") {
    return <PesticideListCard data={result as Record<string, unknown>[]} />;
  }

  // 기본: JSON 표시
  return (
    <div className="rounded-lg border bg-muted/30 px-4 py-3">
      <p className="mb-1 text-xs font-medium text-muted-foreground">{toolName}</p>
      <pre className="max-h-40 overflow-auto text-xs">{JSON.stringify(result, null, 2)}</pre>
    </div>
  );
}

function CustomerListCard({ data }: { data: Record<string, unknown>[] }) {
  return (
    <div className="rounded-lg border bg-muted/30 px-4 py-3">
      <p className="mb-2 text-xs font-medium text-muted-foreground">고객 검색 결과</p>
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b text-left text-xs text-muted-foreground">
            <th className="pb-1 pr-4">이름</th>
            <th className="pb-1 pr-4">연락처</th>
            <th className="pb-1 pr-4">주소</th>
            <th className="pb-1 text-right">외상잔액</th>
          </tr>
        </thead>
        <tbody>
          {data.map((c, i) => (
            <tr key={i} className="border-b last:border-0">
              <td className="py-1 pr-4 font-medium">{String(c.name)}</td>
              <td className="py-1 pr-4">{String(c.mobile)}</td>
              <td className="py-1 pr-4">{String(c.address)}</td>
              <td className="py-1 text-right">{Number(c.credit_balance).toLocaleString()}원</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function CustomerSalesCard({ data }: { data: Record<string, unknown> }) {
  const customer = data.customer as Record<string, unknown>;
  const orders = data.orders as Record<string, unknown>[];
  return (
    <div className="rounded-lg border bg-muted/30 px-4 py-3">
      <p className="mb-1 text-xs font-medium text-muted-foreground">고객 구매 이력</p>
      <div className="mb-2 flex items-center gap-4 text-sm">
        <span className="font-medium">{String(customer.name)}</span>
        <span className="text-muted-foreground">{String(customer.mobile)}</span>
        <span className="ml-auto">외상: <span className="font-medium">{Number(customer.credit_balance).toLocaleString()}원</span></span>
      </div>
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b text-left text-xs text-muted-foreground">
            <th className="pb-1 pr-4">날짜</th>
            <th className="pb-1 pr-4">주문번호</th>
            <th className="pb-1 text-right">금액</th>
          </tr>
        </thead>
        <tbody>
          {orders?.map((o, i) => (
            <tr key={i} className="border-b last:border-0">
              <td className="py-1 pr-4">{String(o.order_date)}</td>
              <td className="py-1 pr-4">{String(o.order_no)}</td>
              <td className="py-1 text-right">{Number(o.total_amount).toLocaleString()}원</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function SalesSummaryCard({ data }: { data: Record<string, unknown>[] }) {
  return (
    <div className="rounded-lg border bg-muted/30 px-4 py-3">
      <p className="mb-2 text-xs font-medium text-muted-foreground">매출 요약</p>
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b text-left text-xs text-muted-foreground">
            <th className="pb-1 pr-4">기간</th>
            <th className="pb-1 pr-4 text-right">건수</th>
            <th className="pb-1 text-right">합계</th>
          </tr>
        </thead>
        <tbody>
          {data.map((r, i) => (
            <tr key={i} className="border-b last:border-0">
              <td className="py-1 pr-4">{String(r.period)}</td>
              <td className="py-1 pr-4 text-right">{Number(r.order_count)}건</td>
              <td className="py-1 text-right">{Number(r.total_amount).toLocaleString()}원</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function InventoryCard({ data }: { data: Record<string, unknown>[] }) {
  return (
    <div className="rounded-lg border bg-muted/30 px-4 py-3">
      <p className="mb-2 text-xs font-medium text-muted-foreground">재고 현황</p>
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b text-left text-xs text-muted-foreground">
            <th className="pb-1 pr-4">품목명</th>
            <th className="pb-1 pr-4">분류</th>
            <th className="pb-1 pr-4 text-right">단가</th>
            <th className="pb-1 text-right">재고</th>
          </tr>
        </thead>
        <tbody>
          {data.map((r, i) => (
            <tr key={i} className="border-b last:border-0">
              <td className="py-1 pr-4 font-medium">{String(r.product_name)}</td>
              <td className="py-1 pr-4">{String(r.category)}</td>
              <td className="py-1 pr-4 text-right">{Number(r.unit_price).toLocaleString()}원</td>
              <td className={`py-1 text-right font-medium ${r.low_stock ? "text-destructive" : ""}`}>
                {Number(r.stock_qty)}{String(r.unit)}
                {r.low_stock && <span className="ml-1 text-xs">⚠</span>}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function PesticideListCard({ data }: { data: Record<string, unknown>[] }) {
  return (
    <div className="rounded-lg border bg-muted/30 px-4 py-3">
      <p className="mb-2 text-xs font-medium text-muted-foreground">농약 검색 결과</p>
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b text-left text-xs text-muted-foreground">
            <th className="pb-1 pr-4">품목명</th>
            <th className="pb-1 pr-4">작물</th>
            <th className="pb-1 pr-4">병해충</th>
            <th className="pb-1 pr-4">희석배수</th>
            <th className="pb-1">안전사용기준</th>
          </tr>
        </thead>
        <tbody>
          {data.map((r, i) => (
            <tr key={i} className="border-b last:border-0">
              <td className="py-1 pr-4 font-medium">{String(r.pestiKorName || r.pestiBrandName || "")}</td>
              <td className="py-1 pr-4">{String(r.cropName || "")}</td>
              <td className="py-1 pr-4">{String(r.diseaseWeedName || "")}</td>
              <td className="py-1 pr-4">{String(r.dilutUnit || "")}</td>
              <td className="py-1">{String(r.useSuittime || "")}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
```

- [ ] **Step 2: web/src/app/(app)/chat/[conversationId]/page.tsx 수정 — Tool 이벤트 처리**

기존 파일을 다음과 같이 수정:

```tsx
"use client";

import { useEffect, useRef, useState, use } from "react";
import { ChatMessage } from "@/components/chat-message";
import { ChatInput } from "@/components/chat-input";
import { ToolResultCard } from "@/components/tool-result-card";
import { type ChatMessage as ChatMessageType, getMessages, sendMessageSSE } from "@/lib/chat";

interface ToolResult {
  id: number;
  toolName: string;
  result: unknown;
}

export default function ChatConversationPage({ params }: { params: Promise<{ conversationId: string }> }) {
  const { conversationId } = use(params);
  const convId = Number(conversationId);

  const [messages, setMessages] = useState<ChatMessageType[]>([]);
  const [streamingContent, setStreamingContent] = useState("");
  const [isStreaming, setIsStreaming] = useState(false);
  const [toolResults, setToolResults] = useState<ToolResult[]>([]);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    getMessages(convId).then(setMessages).catch(() => {});
  }, [convId]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, streamingContent, toolResults]);

  async function handleSend(content: string) {
    const userMsg: ChatMessageType = {
      id: Date.now(),
      role: "user",
      content,
      created_at: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, userMsg]);
    setIsStreaming(true);
    setStreamingContent("");
    setToolResults([]);

    try {
      await sendMessageSSE(
        convId,
        content,
        (chunk) => {
          setStreamingContent((prev) => prev + chunk);
        },
        (_name, _args) => {
          // tool_call 이벤트: UI에서는 결과를 기다림
        },
        (name, result) => {
          setToolResults((prev) => [...prev, { id: Date.now(), toolName: name, result }]);
        },
        () => {
          setStreamingContent((prev) => {
            if (prev) {
              const assistantMsg: ChatMessageType = {
                id: Date.now() + 1,
                role: "assistant",
                content: prev,
                created_at: new Date().toISOString(),
              };
              setMessages((msgs) => [...msgs, assistantMsg]);
            }
            return "";
          });
          setToolResults([]);
          setIsStreaming(false);
        },
      );
    } catch {
      setIsStreaming(false);
      setStreamingContent("");
      setToolResults([]);
    }
  }

  return (
    <div className="flex h-full flex-col">
      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        {messages
          .filter((m) => m.role !== "tool")
          .map((msg) => (
            <ChatMessage key={msg.id} role={msg.role as "user" | "assistant"} content={msg.content} />
          ))}
        {toolResults.map((tr) => (
          <ToolResultCard key={tr.id} toolName={tr.toolName} result={tr.result} />
        ))}
        {streamingContent && <ChatMessage role="assistant" content={streamingContent} />}
        <div ref={bottomRef} />
      </div>
      <ChatInput onSend={handleSend} disabled={isStreaming} />
    </div>
  );
}
```

- [ ] **Step 3: TypeScript 컴파일 검증**

Run: `cd web && npx tsc --noEmit`
Expected: 에러 없음

- [ ] **Step 4: 커밋**

```bash
git add web/src/components/tool-result-card.tsx web/src/app/\(app\)/chat/\[conversationId\]/page.tsx
git commit -m "feat: Tool 결과 카드 UI (고객, 매출, 재고, 농약 검색)"
```

---

## File Map (Phase 3에서 추가/수정되는 파일)

```
crop-dock/
├── api/
│   ├── app/
│   │   ├── config.py              ← (변경 없음)
│   │   ├── models/
│   │   │   ├── __init__.py        ← [수정] Customer, Product, SalesOrder, SalesOrderDetail 임포트
│   │   │   ├── customer.py        ← [신규] Customer 모델
│   │   │   ├── product.py         ← [신규] Product 모델
│   │   │   └── sales_order.py     ← [신규] SalesOrder + SalesOrderDetail 모델
│   │   ├── services/
│   │   │   └── chat.py            ← [수정] execute_tool에 store_id 전달
│   │   └── tools/
│   │       ├── registry.py        ← [수정] 6개 Tool 정의 + store_id 컨텍스트
│   │       └── store_data.py      ← [신규] DB Tool 4종
│   ├── alembic/
│   │   └── env.py                 ← [수정] 새 모델 임포트
│   ├── tests/
│   │   └── test_store_data_tool.py ← [신규] DB Tool 테스트
│   └── seed.py                    ← [수정] 샘플 데이터 추가
│
└── web/
    └── src/
        ├── app/(app)/chat/
        │   └── [conversationId]/
        │       └── page.tsx       ← [수정] Tool 이벤트 처리 + 카드 표시
        └── components/
            └── tool-result-card.tsx ← [신규] Tool 결과 카드 컴포넌트
```
