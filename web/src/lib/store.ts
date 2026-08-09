import { apiFetch } from "./api";

// --- 타입 ---

export interface Customer {
  id: number;
  customer_code: string;
  name: string;
  mobile: string | null;
  address: string | null;
  credit_balance: number;
}

export interface OrderSummary {
  order_no: string;
  order_date: string;
  total_amount: number;
}

export interface CustomerDetail {
  customer: Customer;
  orders: OrderSummary[];
}

export interface Product {
  id: number;
  product_code: string;
  product_name: string;
  category: string | null;
  unit: string | null;
  unit_price: number;
  stock_qty: number;
  low_stock: boolean;
}

export interface SalesSummary {
  period: string;
  order_count: number;
  total_amount: number;
}

export interface OrderItem {
  product_name: string;
  qty: number;
  unit_price: number;
  amount: number;
}

export interface Order {
  id: number;
  order_no: string;
  order_date: string;
  customer_name: string | null;
  total_amount: number;
  items: OrderItem[];
}

export interface DailySales {
  date: string;
  amount: number;
}

export interface CategorySales {
  category: string;
  amount: number;
}

export interface LowStockItem {
  name: string;
  qty: number;
  unit: string;
}

export interface Dashboard {
  today_sales: number;
  today_orders: number;
  low_stock_count: number;
  total_customers: number;
  daily_sales: DailySales[];
  category_sales: CategorySales[];
  low_stock_items: LowStockItem[];
}

// --- 고객 ---

export async function fetchCustomers(name?: string, mobile?: string): Promise<Customer[]> {
  const params = new URLSearchParams();
  if (name) params.set("name", name);
  if (mobile) params.set("mobile", mobile);
  const qs = params.toString();
  return apiFetch<Customer[]>(`/customers${qs ? `?${qs}` : ""}`);
}

export async function fetchCustomerDetail(id: number): Promise<CustomerDetail> {
  return apiFetch<CustomerDetail>(`/customers/${id}`);
}

export async function updateCustomer(id: number, data: Partial<Customer>): Promise<Customer> {
  return apiFetch<Customer>(`/customers/${id}`, { method: "PATCH", json: data });
}

// --- 재고 ---

export async function fetchProducts(productName?: string, category?: string): Promise<Product[]> {
  const params = new URLSearchParams();
  if (productName) params.set("product_name", productName);
  if (category) params.set("category", category);
  const qs = params.toString();
  return apiFetch<Product[]>(`/inventory${qs ? `?${qs}` : ""}`);
}

export async function updateProduct(id: number, data: Partial<Product>): Promise<Product> {
  return apiFetch<Product>(`/inventory/${id}`, { method: "PATCH", json: data });
}

// --- 매출 ---

export async function fetchSalesSummary(startDate: string, endDate: string, groupBy: string = "day"): Promise<SalesSummary[]> {
  return apiFetch<SalesSummary[]>(`/sales/summary?start_date=${startDate}&end_date=${endDate}&group_by=${groupBy}`);
}

export async function fetchOrders(startDate?: string, endDate?: string): Promise<Order[]> {
  const params = new URLSearchParams();
  if (startDate) params.set("start_date", startDate);
  if (endDate) params.set("end_date", endDate);
  const qs = params.toString();
  return apiFetch<Order[]>(`/sales/orders${qs ? `?${qs}` : ""}`);
}

export async function fetchOrderDetail(id: number): Promise<Order> {
  return apiFetch<Order>(`/sales/orders/${id}`);
}

export async function updateOrder(id: number, data: Record<string, unknown>): Promise<Order> {
  return apiFetch<Order>(`/sales/orders/${id}`, { method: "PATCH", json: data });
}

export async function deleteOrder(id: number): Promise<void> {
  await apiFetch(`/sales/orders/${id}`, { method: "DELETE" });
}

// --- 대시보드 ---

export async function fetchDashboard(): Promise<Dashboard> {
  return apiFetch<Dashboard>("/dashboard/summary");
}
