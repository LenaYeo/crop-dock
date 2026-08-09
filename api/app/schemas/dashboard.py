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
