import asyncio

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import async_session, engine, Base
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
        await db.commit()
        print("시드 데이터 생성 완료: STORE001 / admin:admin123 / staff1:staff123")


if __name__ == "__main__":
    asyncio.run(seed())
