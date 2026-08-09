"use client";

import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import {
  type Customer,
  type CustomerDetail,
  fetchCustomerDetail,
  fetchCustomers,
  updateCustomer,
} from "@/lib/store";

export default function CustomersPage() {
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [searchName, setSearchName] = useState("");
  const [searchMobile, setSearchMobile] = useState("");
  const [selected, setSelected] = useState<CustomerDetail | null>(null);
  const [editId, setEditId] = useState<number | null>(null);
  const [editData, setEditData] = useState<Partial<Customer>>({});

  async function handleSearch() {
    const data = await fetchCustomers(searchName || undefined, searchMobile || undefined);
    setCustomers(data);
    setSelected(null);
    setEditId(null);
  }

  useEffect(() => {
    handleSearch();
  }, []);

  async function handleRowClick(c: Customer) {
    if (editId === c.id) return;
    const detail = await fetchCustomerDetail(c.id);
    setSelected(detail);
    setEditId(null);
  }

  function startEdit(c: Customer) {
    setEditId(c.id);
    setEditData({ name: c.name, mobile: c.mobile ?? "", address: c.address ?? "", credit_balance: c.credit_balance });
  }

  async function saveEdit() {
    if (editId == null) return;
    const updated = await updateCustomer(editId, editData);
    setCustomers((prev) => prev.map((c) => (c.id === editId ? updated : c)));
    setEditId(null);
    setEditData({});
  }

  return (
    <div className="p-6 space-y-4">
      <h1 className="text-xl font-semibold">고객 관리</h1>

      <div className="flex gap-2">
        <input
          type="text"
          placeholder="이름"
          value={searchName}
          onChange={(e) => setSearchName(e.target.value)}
          className="rounded border px-3 py-2 text-sm"
        />
        <input
          type="text"
          placeholder="연락처"
          value={searchMobile}
          onChange={(e) => setSearchMobile(e.target.value)}
          className="rounded border px-3 py-2 text-sm"
        />
        <Button onClick={handleSearch}>검색</Button>
      </div>

      <table className="w-full text-sm">
        <thead>
          <tr className="border-b text-left text-xs text-muted-foreground">
            <th className="pb-2 pr-4">이름</th>
            <th className="pb-2 pr-4">연락처</th>
            <th className="pb-2 pr-4">주소</th>
            <th className="pb-2 text-right">외상잔액</th>
            <th className="pb-2 w-20" />
          </tr>
        </thead>
        <tbody>
          {customers.map((c) => (
            <tr
              key={c.id}
              className="border-b cursor-pointer hover:bg-muted/50"
              onClick={() => handleRowClick(c)}
            >
              {editId === c.id ? (
                <>
                  <td className="py-2 pr-4">
                    <input className="w-full rounded border px-2 py-1 text-sm" value={editData.name ?? ""} onChange={(e) => setEditData({ ...editData, name: e.target.value })} />
                  </td>
                  <td className="py-2 pr-4">
                    <input className="w-full rounded border px-2 py-1 text-sm" value={editData.mobile ?? ""} onChange={(e) => setEditData({ ...editData, mobile: e.target.value })} />
                  </td>
                  <td className="py-2 pr-4">
                    <input className="w-full rounded border px-2 py-1 text-sm" value={editData.address ?? ""} onChange={(e) => setEditData({ ...editData, address: e.target.value })} />
                  </td>
                  <td className="py-2 text-right">
                    <input className="w-24 rounded border px-2 py-1 text-sm text-right" type="number" value={editData.credit_balance ?? 0} onChange={(e) => setEditData({ ...editData, credit_balance: Number(e.target.value) })} />
                  </td>
                  <td className="py-2 flex gap-1">
                    <Button size="sm" onClick={(e) => { e.stopPropagation(); saveEdit(); }}>저장</Button>
                    <Button size="sm" variant="ghost" onClick={(e) => { e.stopPropagation(); setEditId(null); }}>취소</Button>
                  </td>
                </>
              ) : (
                <>
                  <td className="py-2 pr-4 font-medium">{c.name}</td>
                  <td className="py-2 pr-4">{c.mobile}</td>
                  <td className="py-2 pr-4">{c.address}</td>
                  <td className="py-2 text-right">{c.credit_balance.toLocaleString()}원</td>
                  <td className="py-2">
                    <Button size="sm" variant="ghost" onClick={(e) => { e.stopPropagation(); startEdit(c); }}>수정</Button>
                  </td>
                </>
              )}
            </tr>
          ))}
        </tbody>
      </table>

      {customers.length === 0 && <p className="text-center text-sm text-muted-foreground">고객 데이터가 없습니다.</p>}

      {selected && (
        <div className="rounded-lg border p-4 space-y-2">
          <p className="text-sm font-medium">{selected.customer.name} 구매이력</p>
          {selected.orders.length === 0 ? (
            <p className="text-sm text-muted-foreground">구매이력이 없습니다.</p>
          ) : (
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b text-left text-xs text-muted-foreground">
                  <th className="pb-1 pr-4">날짜</th>
                  <th className="pb-1 pr-4">주문번호</th>
                  <th className="pb-1 text-right">금액</th>
                </tr>
              </thead>
              <tbody>
                {selected.orders.map((o, i) => (
                  <tr key={i} className="border-b last:border-0">
                    <td className="py-1 pr-4">{o.order_date}</td>
                    <td className="py-1 pr-4">{o.order_no}</td>
                    <td className="py-1 text-right">{o.total_amount.toLocaleString()}원</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}
    </div>
  );
}
