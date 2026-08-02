"use client";

interface ToolResultCardProps {
  toolName: string;
  result: unknown;
}

export function ToolResultCard({ toolName, result }: ToolResultCardProps) {
  if (!result || typeof result !== "object") return null;

  // 에러 결과 처리
  if ("error" in (result as Record<string, unknown>)) {
    const error = (result as Record<string, unknown>).error;
    return (
      <div className="rounded-lg border border-destructive/30 bg-destructive/5 px-4 py-3 text-sm text-destructive">
        <p className="font-medium">오류</p>
        <p>{String(error)}</p>
      </div>
    );
  }

  if (toolName === "search_customer") {
    return <CustomerListCard data={result as Record<string, unknown>[]} />;
  }
  if (toolName === "get_customer_sales") {
    return <CustomerSalesCard data={result as Record<string, unknown>} />;
  }
  if (toolName === "get_sales_summary") {
    return <SalesSummaryCard data={result as Record<string, unknown>[]} />;
  }
  if (toolName === "get_inventory") {
    return <InventoryCard data={result as Record<string, unknown>[]} />;
  }
  if (toolName === "search_pesticide") {
    return <PesticideListCard data={result as Record<string, unknown>[]} />;
  }

  // 기본: JSON 표시
  return (
    <div className="rounded-lg border bg-muted/30 px-4 py-3">
      <p className="mb-1 text-xs font-medium text-muted-foreground">{toolName}</p>
      <pre className="max-h-40 overflow-auto text-xs">{JSON.stringify(result, null, 2)}</pre>
    </div>
  );
}

function CustomerListCard({ data }: { data: Record<string, unknown>[] }) {
  return (
    <div className="rounded-lg border bg-muted/30 px-4 py-3">
      <p className="mb-2 text-xs font-medium text-muted-foreground">고객 검색 결과</p>
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b text-left text-xs text-muted-foreground">
            <th className="pb-1 pr-4">이름</th>
            <th className="pb-1 pr-4">연락처</th>
            <th className="pb-1 pr-4">주소</th>
            <th className="pb-1 text-right">외상잔액</th>
          </tr>
        </thead>
        <tbody>
          {data.map((c, i) => (
            <tr key={i} className="border-b last:border-0">
              <td className="py-1 pr-4 font-medium">{String(c.name)}</td>
              <td className="py-1 pr-4">{String(c.mobile)}</td>
              <td className="py-1 pr-4">{String(c.address)}</td>
              <td className="py-1 text-right">{Number(c.credit_balance).toLocaleString()}원</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function CustomerSalesCard({ data }: { data: Record<string, unknown> }) {
  const customer = data.customer as Record<string, unknown>;
  const orders = (data.orders as Record<string, unknown>[]) ?? [];
  return (
    <div className="rounded-lg border bg-muted/30 px-4 py-3">
      <p className="mb-1 text-xs font-medium text-muted-foreground">고객 구매 이력</p>
      <div className="mb-2 flex items-center gap-4 text-sm">
        <span className="font-medium">{String(customer.name)}</span>
        <span className="text-muted-foreground">{String(customer.mobile)}</span>
        <span className="ml-auto">외상: <span className="font-medium">{Number(customer.credit_balance).toLocaleString()}원</span></span>
      </div>
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b text-left text-xs text-muted-foreground">
            <th className="pb-1 pr-4">날짜</th>
            <th className="pb-1 pr-4">주문번호</th>
            <th className="pb-1 text-right">금액</th>
          </tr>
        </thead>
        <tbody>
          {orders.map((o, i) => (
            <tr key={i} className="border-b last:border-0">
              <td className="py-1 pr-4">{String(o.order_date)}</td>
              <td className="py-1 pr-4">{String(o.order_no)}</td>
              <td className="py-1 text-right">{Number(o.total_amount).toLocaleString()}원</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function SalesSummaryCard({ data }: { data: Record<string, unknown>[] }) {
  return (
    <div className="rounded-lg border bg-muted/30 px-4 py-3">
      <p className="mb-2 text-xs font-medium text-muted-foreground">매출 요약</p>
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b text-left text-xs text-muted-foreground">
            <th className="pb-1 pr-4">기간</th>
            <th className="pb-1 pr-4 text-right">건수</th>
            <th className="pb-1 text-right">합계</th>
          </tr>
        </thead>
        <tbody>
          {data.map((r, i) => (
            <tr key={i} className="border-b last:border-0">
              <td className="py-1 pr-4">{String(r.period)}</td>
              <td className="py-1 pr-4 text-right">{Number(r.order_count)}건</td>
              <td className="py-1 text-right">{Number(r.total_amount).toLocaleString()}원</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function InventoryCard({ data }: { data: Record<string, unknown>[] }) {
  return (
    <div className="rounded-lg border bg-muted/30 px-4 py-3">
      <p className="mb-2 text-xs font-medium text-muted-foreground">재고 현황</p>
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b text-left text-xs text-muted-foreground">
            <th className="pb-1 pr-4">품목명</th>
            <th className="pb-1 pr-4">분류</th>
            <th className="pb-1 pr-4 text-right">단가</th>
            <th className="pb-1 text-right">재고</th>
          </tr>
        </thead>
        <tbody>
          {data.map((r, i) => {
            const isLowStock = Boolean(r.low_stock);
            return (
              <tr key={i} className="border-b last:border-0">
                <td className="py-1 pr-4 font-medium">{String(r.product_name)}</td>
                <td className="py-1 pr-4">{String(r.category)}</td>
                <td className="py-1 pr-4 text-right">{Number(r.unit_price).toLocaleString()}원</td>
                <td className={`py-1 text-right font-medium ${isLowStock ? "text-destructive" : ""}`}>
                  {Number(r.stock_qty)}{String(r.unit)}
                  {isLowStock && <span className="ml-1 text-xs">⚠</span>}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function PesticideListCard({ data }: { data: Record<string, unknown>[] }) {
  return (
    <div className="rounded-lg border bg-muted/30 px-4 py-3">
      <p className="mb-2 text-xs font-medium text-muted-foreground">농약 검색 결과</p>
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b text-left text-xs text-muted-foreground">
            <th className="pb-1 pr-4">품목명</th>
            <th className="pb-1 pr-4">작물</th>
            <th className="pb-1 pr-4">병해충</th>
            <th className="pb-1 pr-4">희석배수</th>
            <th className="pb-1">안전사용기준</th>
          </tr>
        </thead>
        <tbody>
          {data.map((r, i) => {
            const pestiName = String(r.pestiKorName || r.pestiBrandName || "");
            const cropName = String(r.cropName || "");
            const diseaseWeedName = String(r.diseaseWeedName || "");
            const dilutUnit = String(r.dilutUnit || "");
            const useSuittime = String(r.useSuittime || "");
            return (
              <tr key={i} className="border-b last:border-0">
                <td className="py-1 pr-4 font-medium">{pestiName}</td>
                <td className="py-1 pr-4">{cropName}</td>
                <td className="py-1 pr-4">{diseaseWeedName}</td>
                <td className="py-1 pr-4">{dilutUnit}</td>
                <td className="py-1">{useSuittime}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
