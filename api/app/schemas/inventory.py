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
