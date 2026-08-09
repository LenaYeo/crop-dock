# 매장 관리 페이지 (고객/재고/매출/대시보드) 설계

## 목표

POS에서 DB에 부어놓은 매장 데이터(고객, 상품, 매출)를 웹에서 조회/검색/수정/삭제할 수 있는 4개 관리 페이지를 만든다. 대시보드는 이 데이터를 집계하여 KPI 카드와 차트로 보여준다.

## 아키텍처

**방식 B: 서비스 레이어 분리**

- `services/` 아래 도메인별 파일이 쿼리 로직 소유
- `routers/`는 HTTP 레이어만 담당 (인증, 파라미터 파싱, 서비스 호출)
- 채팅 tool도 `services/`를 직접 호출 (`registry.py`의 `_TOOL_MAP`이 서비스 함수 참조)

## 기술 스택

- BE: FastAPI, SQLAlchemy async, Pydantic v2
- FE: Next.js App Router, TypeScript, Tailwind CSS, shadcn/ui
- 차트: recharts
- 날짜 선택: 네이티브 `<input type="date">`

---

## 1. 백엔드

### 파일 구조

```
api/app/
├── services/
│   ├── customer.py
│   ├── inventory.py
│   ├── sales.py
│   └── dashboard.py
├── routers/
│   ├── customers.py
│   ├── inventory.py
│   ├── sales.py
│   └── dashboard.py
├── schemas/
│   ├── customer.py
│   ├── inventory.py
│   ├── sales.py
│   └── dashboard.py
└── tools/
    └── registry.py      # _TOOL_MAP이 services 직접 참조
```

### 엔드포인트

| Method | Path | 설명 |
|--------|------|------|
| GET | `/customers` | 고객 검색 (query: name, mobile) |
| GET | `/customers/{id}` | 고객 상세 + 구매이력 |
| PATCH | `/customers/{id}` | 고객 정보 수정 (전체 필드) |
| GET | `/inventory` | 재고 목록 (query: product_name, category) |
| PATCH | `/inventory/{id}` | 재고 정보 수정 (전체 필드) |
| GET | `/sales/summary` | 기간별 매출 집계 (query: start_date, end_date, group_by) |
| GET | `/sales/orders` | 주문 목록 (query: start_date, end_date, customer_id) |
| GET | `/sales/orders/{id}` | 주문 상세 (품목 포함) |
| PATCH | `/sales/orders/{id}` | 주문 수정 |
| DELETE | `/sales/orders/{id}` | 주문 삭제 |
| GET | `/dashboard/summary` | KPI + 차트 데이터 일괄 |

모든 엔드포인트는 `get_current_user`로 인증, `user.store_id`로 데이터 격리.

### Pydantic 스키마

#### 고객 (`schemas/customer.py`)

```python
class CustomerResponse(BaseModel):
    id: int
    customer_code: str
    name: str
    mobile: str | None
    address: str | None
    credit_balance: int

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

#### 재고 (`schemas/inventory.py`)

```python
class ProductResponse(BaseModel):
    id: int
    product_code: str
    product_name: str
    category: str | None
    unit: str | None
    unit_price: int
    stock_qty: int
    low_stock: bool  # stock_qty <= 5

class ProductUpdate(BaseModel):
    product_name: str | None = None
    category: str | None = None
    unit: str | None = None
    unit_price: int | None = None
    stock_qty: int | None = None
```

#### 매출 (`schemas/sales.py`)

```python
class SalesSummaryResponse(BaseModel):
    period: str
    order_count: int
    total_amount: int

class OrderDetailResponse(BaseModel):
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
    items: list[OrderDetailResponse]

class OrderUpdate(BaseModel):
    order_date: str | None = None
    customer_id: int | None = None
    total_amount: int | None = None
```

#### 대시보드 (`schemas/dashboard.py`)

```python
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
    daily_sales: list[DailySales]        # 최근 7일
    category_sales: list[CategorySales]  # 카테고리별
    low_stock_items: list[LowStockItem]  # 저재고 품목
```

### 서비스 레이어

각 서비스 함수는 `db: AsyncSession`과 `store_id: int`을 파라미터로 받는다.

#### `services/customer.py`
- `search_customers(db, store_id, name?, mobile?) -> list[Customer]`
- `get_customer_detail(db, store_id, customer_id) -> Customer + orders`
- `update_customer(db, store_id, customer_id, data: CustomerUpdate) -> Customer`

#### `services/inventory.py`
- `list_products(db, store_id, product_name?, category?) -> list[Product]`
- `update_product(db, store_id, product_id, data: ProductUpdate) -> Product`

#### `services/sales.py`
- `get_sales_summary(db, store_id, start_date, end_date, group_by) -> list[dict]`
- `list_orders(db, store_id, start_date?, end_date?, customer_id?) -> list[SalesOrder]`
- `get_order_detail(db, store_id, order_id) -> SalesOrder + details`
- `update_order(db, store_id, order_id, data: OrderUpdate) -> SalesOrder`
- `delete_order(db, store_id, order_id) -> None`

#### `services/dashboard.py`
- `get_dashboard(db, store_id) -> DashboardResponse`
  - 오늘 매출/건수: `SalesOrder` WHERE `order_date = today`
  - 저재고: `Product` WHERE `stock_qty <= 5`
  - 총 고객: `Customer` COUNT
  - 7일 매출 추이: `SalesOrder` GROUP BY `order_date` 최근 7일
  - 카테고리별: `SalesOrderDetail` JOIN `Product` GROUP BY `category`

### registry.py 연결

`registry.py`의 `_TOOL_MAP`이 서비스 함수를 직접 참조하도록 변경:

```python
# registry.py
from app.services.customer import search_customers, get_customer_sales
from app.services.inventory import list_products
from app.services.sales import get_sales_summary

_TOOL_MAP = {
    "search_customer": search_customers,
    "get_customer_sales": get_customer_sales,
    "get_inventory": list_products,
    "get_sales_summary": get_sales_summary,
    ...
}
```

서비스 함수의 시그니처는 `(db, store_id, ...)` 형태이므로, `chat.py`의 tool 실행부에서 `async_session()`을 열어 `db`를 넘긴다. 서비스 함수는 dict를 반환하고, router에서는 Pydantic 스키마로 변환한다.

---

## 2. 프론트엔드

### 파일 구조

```
web/src/
├── app/(app)/
│   ├── customers/page.tsx
│   ├── inventory/page.tsx
│   ├── sales/page.tsx
│   └── dashboard/page.tsx
├── lib/
│   └── store.ts          # API 호출 함수
└── components/
    └── sidebar.tsx        # enabled: true 4개
```

### API 함수 (`lib/store.ts`)

```typescript
// 고객
fetchCustomers(name?, mobile?): Promise<CustomerResponse[]>
fetchCustomerDetail(id): Promise<CustomerDetailResponse>
updateCustomer(id, data): Promise<CustomerResponse>

// 재고
fetchProducts(productName?, category?): Promise<ProductResponse[]>
updateProduct(id, data): Promise<ProductResponse>

// 매출
fetchSalesSummary(startDate, endDate, groupBy): Promise<SalesSummaryResponse[]>
fetchOrders(startDate?, endDate?, customerId?): Promise<OrderResponse[]>
fetchOrderDetail(id): Promise<OrderResponse>
updateOrder(id, data): Promise<OrderResponse>
deleteOrder(id): Promise<void>

// 대시보드
fetchDashboard(): Promise<DashboardResponse>
```

### 페이지 UI

#### 고객 관리 (`/customers`)
- 상단: 이름 입력 + 연락처 입력 + 검색 버튼
- 테이블: 이름, 연락처, 주소, 외상잔액 (4열)
- 행 클릭 → 아래에 구매이력 테이블 펼침 + 인라인 수정 모드
- 인라인 수정: 각 필드가 input으로 변환, 저장/취소 버튼
- 외상잔액은 숫자 포맷 (1,000원)

#### 재고 관리 (`/inventory`)
- 상단: 품목명 검색 + 카테고리 드롭다운 (select) + 검색 버튼
- 테이블: 품목명, 분류, 단위, 단가, 재고수량 (5열)
- 재고 5개 이하: 행 빨간 강조 (`text-destructive`)
- 행 클릭 → 인라인 수정

#### 매출장 (`/sales`)
- 상단: 시작일 date input + 종료일 date input + 일별/월별 토글 버튼
- 집계 테이블: 기간, 건수, 합계 (3열)
- 기간 행 클릭 → 해당일/월 주문 목록 펼침
- 주문 행: 주문번호, 고객명, 금액, 수정/삭제 버튼
- 수정: 인라인 편집
- 삭제: 확인 후 삭제

#### 대시보드 (`/dashboard`)
- KPI 카드 4개 (그리드 2x2 또는 4열):
  - 오늘 매출 (금액)
  - 오늘 주문 건수
  - 저재고 품목 수
  - 총 고객 수
- 차트 3개 (그리드 배치):
  - 최근 7일 매출 추이: recharts `BarChart`
  - 카테고리별 매출 비율: recharts `PieChart`
  - 저재고 현황: recharts 횡 `BarChart`

### 공통 패턴
- 인라인 수정: 행 클릭 시 해당 행만 편집 모드, 나머지 행은 읽기 전용
- 에러 처리: API 에러 시 toast 또는 인라인 에러 메시지
- 로딩: 데이터 fetch 중 스켈레톤 또는 "로딩 중..." 텍스트
- 빈 상태: "데이터가 없습니다" 메시지

---

## 3. 개발 순서

1. **고객 관리** — 가장 기본적인 검색+목록+수정 패턴 확립
2. **재고 관리** — 동일 패턴 + 필터 드롭다운
3. **매출장** — 기간 조회 + 집계 + 주문 CRUD
4. **대시보드** — 위 3개 데이터 집계 + recharts

각 페이지를 BE(서비스+라우터+스키마) → FE(API+페이지) 순으로 완성하고 커밋.

---

## 4. 수정 파일 요약

| 파일 | 변경 |
|------|------|
| `api/app/services/customer.py` | 신규 |
| `api/app/services/inventory.py` | 신규 |
| `api/app/services/sales.py` | 신규 |
| `api/app/services/dashboard.py` | 신규 |
| `api/app/routers/customers.py` | 신규 |
| `api/app/routers/inventory.py` | 신규 |
| `api/app/routers/sales.py` | 신규 |
| `api/app/routers/dashboard.py` | 신규 |
| `api/app/schemas/customer.py` | 신규 |
| `api/app/schemas/inventory.py` | 신규 |
| `api/app/schemas/sales.py` | 신규 |
| `api/app/schemas/dashboard.py` | 신규 |
| `api/app/main.py` | router include 4개 추가 |
| `api/app/tools/registry.py` | _TOOL_MAP이 services 직접 참조 |
| `api/app/services/chat.py` | tool 실행부에서 db 세션 주입 |
| `web/src/lib/store.ts` | 신규 — API 호출 함수 |
| `web/src/app/(app)/customers/page.tsx` | 신규 |
| `web/src/app/(app)/inventory/page.tsx` | 신규 |
| `web/src/app/(app)/sales/page.tsx` | 신규 |
| `web/src/app/(app)/dashboard/page.tsx` | 신규 |
| `web/src/components/sidebar.tsx` | enabled: true 4개 |
| `web/package.json` | recharts 추가 |
