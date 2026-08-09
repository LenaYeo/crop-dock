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
