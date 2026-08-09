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
