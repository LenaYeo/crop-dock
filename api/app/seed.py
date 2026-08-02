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
        so4.total_amount = 20000
        await db.commit()
        print("시드 데이터 생성 완료: STORE001 / admin:admin123 / staff1:staff123")
        print("  고객 3명, 품목 5종, 매출 4건 추가")


if __name__ == "__main__":
    asyncio.run(seed())
