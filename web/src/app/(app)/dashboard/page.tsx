"use client";

import { useEffect, useState } from "react";
import { Bar, BarChart, Cell, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { type Dashboard, fetchDashboard } from "@/lib/store";

const COLORS = ["#2563eb", "#16a34a", "#ea580c", "#9333ea", "#dc2626", "#0891b2"];

export default function DashboardPage() {
  const [data, setData] = useState<Dashboard | null>(null);

  useEffect(() => {
    fetchDashboard().then(setData).catch(() => {});
  }, []);

  if (!data) return <div className="p-6 text-sm text-muted-foreground">로딩 중...</div>;

  return (
    <div className="p-6 space-y-6">
      <h1 className="text-xl font-semibold">대시보드</h1>

      {/* KPI 카드 */}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <KpiCard label="오늘 매출" value={`${data.today_sales.toLocaleString()}원`} />
        <KpiCard label="오늘 주문" value={`${data.today_orders}건`} />
        <KpiCard label="저재고 품목" value={`${data.low_stock_count}개`} alert={data.low_stock_count > 0} />
        <KpiCard label="총 고객" value={`${data.total_customers}명`} />
      </div>

      {/* 차트 */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* 매출 추이 */}
        <div className="rounded-lg border p-4">
          <p className="mb-4 text-sm font-medium">최근 7일 매출 추이</p>
          {data.daily_sales.length > 0 ? (
            <ResponsiveContainer width="100%" height={250}>
              <BarChart data={data.daily_sales}>
                <XAxis dataKey="date" tick={{ fontSize: 12 }} tickFormatter={(v: string) => v.slice(5)} />
                <YAxis tick={{ fontSize: 12 }} tickFormatter={(v: number) => `${(v / 10000).toFixed(0)}만`} />
                <Tooltip formatter={(v: number) => `${v.toLocaleString()}원`} />
                <Bar dataKey="amount" fill="#2563eb" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <p className="text-sm text-muted-foreground">데이터 없음</p>
          )}
        </div>

        {/* 카테고리별 매출 */}
        <div className="rounded-lg border p-4">
          <p className="mb-4 text-sm font-medium">카테고리별 매출 비율</p>
          {data.category_sales.length > 0 ? (
            <ResponsiveContainer width="100%" height={250}>
              <PieChart>
                <Pie data={data.category_sales} dataKey="amount" nameKey="category" cx="50%" cy="50%" outerRadius={80} label={({ category, percent }: { category: string; percent: number }) => `${category} ${(percent * 100).toFixed(0)}%`}>
                  {data.category_sales.map((_, i) => (
                    <Cell key={i} fill={COLORS[i % COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip formatter={(v: number) => `${v.toLocaleString()}원`} />
              </PieChart>
            </ResponsiveContainer>
          ) : (
            <p className="text-sm text-muted-foreground">데이터 없음</p>
          )}
        </div>

        {/* 저재고 현황 */}
        <div className="rounded-lg border p-4 lg:col-span-2">
          <p className="mb-4 text-sm font-medium">저재고 현황</p>
          {data.low_stock_items.length > 0 ? (
            <ResponsiveContainer width="100%" height={Math.max(150, data.low_stock_items.length * 40)}>
              <BarChart data={data.low_stock_items} layout="vertical">
                <XAxis type="number" tick={{ fontSize: 12 }} />
                <YAxis dataKey="name" type="category" tick={{ fontSize: 12 }} width={120} />
                <Tooltip formatter={(v: number, _: string, props: { payload: { unit: string } }) => `${v}${props.payload.unit}`} />
                <Bar dataKey="qty" fill="#dc2626" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <p className="text-sm text-muted-foreground">저재고 품목 없음</p>
          )}
        </div>
      </div>
    </div>
  );
}

function KpiCard({ label, value, alert }: { label: string; value: string; alert?: boolean }) {
  return (
    <div className={`rounded-lg border p-4 ${alert ? "border-destructive/50 bg-destructive/5" : ""}`}>
      <p className="text-xs text-muted-foreground">{label}</p>
      <p className="mt-1 text-2xl font-bold">{value}</p>
    </div>
  );
}
