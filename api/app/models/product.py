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
