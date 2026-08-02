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
