"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import {
  type Order,
  type SalesSummary,
  deleteOrder,
  fetchOrders,
  fetchSalesSummary,
  updateOrder,
} from "@/lib/store";

export default function SalesPage() {
  const today = new Date().toISOString().slice(0, 10);
  const monthAgo = new Date(Date.now() - 30 * 86400000).toISOString().slice(0, 10);

  const [startDate, setStartDate] = useState(monthAgo);
  const [endDate, setEndDate] = useState(today);
  const [groupBy, setGroupBy] = useState<"day" | "month">("day");
  const [summary, setSummary] = useState<SalesSummary[]>([]);
  const [orders, setOrders] = useState<Order[]>([]);
  const [expandedPeriod, setExpandedPeriod] = useState<string | null>(null);
  const [editId, setEditId] = useState<number | null>(null);
  const [editData, setEditData] = useState<Record<string, unknown>>({});

  async function handleSearch() {
    const data = await fetchSalesSummary(startDate, endDate, groupBy);
    setSummary(data);
    setOrders([]);
    setExpandedPeriod(null);
  }

  async function handlePeriodClick(period: string) {
    if (expandedPeriod === period) {
      setExpandedPeriod(null);
      setOrders([]);
      return;
    }
    let sd = period;
    let ed = period;
    if (groupBy === "month") {
      sd = `${period}-01`;
      const [y, m] = period.split("-").map(Number);
      const lastDay = new Date(y, m, 0).getDate();
      ed = `${period}-${String(lastDay).padStart(2, "0")}`;
    }
    const data = await fetchOrders(sd, ed);
    setOrders(data);
    setExpandedPeriod(period);
    setEditId(null);
  }

  async function handleSaveOrder() {
    if (editId == null) return;
    const updated = await updateOrder(editId, editData);
    setOrders((prev) => prev.map((o) => (o.id === editId ? updated : o)));
    setEditId(null);
    setEditData({});
  }

  async function handleDeleteOrder(id: number) {
    if (!confirm("이 주문을 삭제하시겠습니까?")) return;
    await deleteOrder(id);
    setOrders((prev) => prev.filter((o) => o.id !== id));
  }

  return (
    <div className="p-6 space-y-4">
      <h1 className="text-xl font-semibold">매출장</h1>

      <div className="flex gap-2 items-center">
        <input type="date" value={startDate} onChange={(e) => setStartDate(e.target.value)} className="rounded border px-3 py-2 text-sm" />
        <span className="text-sm text-muted-foreground">~</span>
        <input type="date" value={endDate} onChange={(e) => setEndDate(e.target.value)} className="rounded border px-3 py-2 text-sm" />
        <div className="flex rounded border overflow-hidden text-sm">
          <button className={`px-3 py-2 ${groupBy === "day" ? "bg-primary text-primary-foreground" : ""}`} onClick={() => setGroupBy("day")}>일별</button>
          <button className={`px-3 py-2 ${groupBy === "month" ? "bg-primary text-primary-foreground" : ""}`} onClick={() => setGroupBy("month")}>월별</button>
        </div>
        <Button onClick={handleSearch}>조회</Button>
      </div>

      <table className="w-full text-sm">
        <thead>
          <tr className="border-b text-left text-xs text-muted-foreground">
            <th className="pb-2 pr-4">기간</th>
            <th className="pb-2 pr-4 text-right">건수</th>
            <th className="pb-2 text-right">합계</th>
          </tr>
        </thead>
        <tbody>
          {summary.map((s) => (
            <tr key={s.period} className="border-b cursor-pointer hover:bg-muted/50" onClick={() => handlePeriodClick(s.period)}>
              <td className="py-2 pr-4">{s.period}</td>
              <td className="py-2 pr-4 text-right">{s.order_count}건</td>
              <td className="py-2 text-right">{s.total_amount.toLocaleString()}원</td>
            </tr>
          ))}
        </tbody>
      </table>

      {summary.length === 0 && <p className="text-center text-sm text-muted-foreground">매출 데이터가 없습니다.</p>}

      {expandedPeriod && orders.length > 0 && (
        <div className="rounded-lg border p-4 space-y-2">
          <p className="text-sm font-medium">{expandedPeriod} 주문 목록</p>
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b text-left text-xs text-muted-foreground">
                <th className="pb-1 pr-4">주문번호</th>
                <th className="pb-1 pr-4">고객</th>
                <th className="pb-1 pr-4 text-right">금액</th>
                <th className="pb-1 w-28" />
              </tr>
            </thead>
            <tbody>
              {orders.map((o) => (
                <tr key={o.id} className="border-b last:border-0">
                  {editId === o.id ? (
                    <>
                      <td className="py-1 pr-4">{o.order_no}</td>
                      <td className="py-1 pr-4">{o.customer_name ?? "-"}</td>
                      <td className="py-1 pr-4 text-right">
                        <input className="w-24 rounded border px-2 py-1 text-sm text-right" type="number" value={(editData.total_amount as number) ?? 0} onChange={(e) => setEditData({ ...editData, total_amount: Number(e.target.value) })} />
                      </td>
                      <td className="py-1 flex gap-1">
                        <Button size="sm" onClick={handleSaveOrder}>저장</Button>
                        <Button size="sm" variant="ghost" onClick={() => setEditId(null)}>취소</Button>
                      </td>
                    </>
                  ) : (
                    <>
                      <td className="py-1 pr-4">{o.order_no}</td>
                      <td className="py-1 pr-4">{o.customer_name ?? "-"}</td>
                      <td className="py-1 pr-4 text-right">{o.total_amount.toLocaleString()}원</td>
                      <td className="py-1 flex gap-1">
                        <Button size="sm" variant="ghost" onClick={() => { setEditId(o.id); setEditData({ total_amount: o.total_amount }); }}>수정</Button>
                        <Button size="sm" variant="ghost" className="text-destructive" onClick={() => handleDeleteOrder(o.id)}>삭제</Button>
                      </td>
                    </>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
