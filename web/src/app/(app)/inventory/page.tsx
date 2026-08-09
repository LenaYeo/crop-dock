"use client";

import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { type Product, fetchProducts, updateProduct } from "@/lib/store";

export default function InventoryPage() {
  const [products, setProducts] = useState<Product[]>([]);
  const [searchName, setSearchName] = useState("");
  const [searchCategory, setSearchCategory] = useState("");
  const [editId, setEditId] = useState<number | null>(null);
  const [editData, setEditData] = useState<Partial<Product>>({});

  async function handleSearch() {
    const data = await fetchProducts(searchName || undefined, searchCategory || undefined);
    setProducts(data);
    setEditId(null);
  }

  useEffect(() => {
    handleSearch();
  }, []);

  function startEdit(p: Product) {
    setEditId(p.id);
    setEditData({
      product_name: p.product_name,
      category: p.category ?? "",
      unit: p.unit ?? "",
      unit_price: p.unit_price,
      stock_qty: p.stock_qty,
    });
  }

  async function saveEdit() {
    if (editId == null) return;
    const updated = await updateProduct(editId, editData);
    setProducts((prev) => prev.map((p) => (p.id === editId ? updated : p)));
    setEditId(null);
    setEditData({});
  }

  return (
    <div className="p-6 space-y-4">
      <h1 className="text-xl font-semibold">재고 관리</h1>

      <div className="flex gap-2">
        <input
          type="text"
          placeholder="품목명"
          value={searchName}
          onChange={(e) => setSearchName(e.target.value)}
          className="rounded border px-3 py-2 text-sm"
        />
        <select
          value={searchCategory}
          onChange={(e) => setSearchCategory(e.target.value)}
          className="rounded border px-3 py-2 text-sm"
        >
          <option value="">전체 분류</option>
          <option value="살균제">살균제</option>
          <option value="살충제">살충제</option>
          <option value="제초제">제초제</option>
          <option value="비료">비료</option>
          <option value="기타">기타</option>
        </select>
        <Button onClick={handleSearch}>검색</Button>
      </div>

      <table className="w-full text-sm">
        <thead>
          <tr className="border-b text-left text-xs text-muted-foreground">
            <th className="pb-2 pr-4">품목명</th>
            <th className="pb-2 pr-4">분류</th>
            <th className="pb-2 pr-4">단위</th>
            <th className="pb-2 pr-4 text-right">단가</th>
            <th className="pb-2 text-right">재고</th>
            <th className="pb-2 w-20" />
          </tr>
        </thead>
        <tbody>
          {products.map((p) => (
            <tr key={p.id} className={`border-b ${p.low_stock ? "text-destructive" : ""}`}>
              {editId === p.id ? (
                <>
                  <td className="py-2 pr-4">
                    <input className="w-full rounded border px-2 py-1 text-sm" value={editData.product_name ?? ""} onChange={(e) => setEditData({ ...editData, product_name: e.target.value })} />
                  </td>
                  <td className="py-2 pr-4">
                    <input className="w-full rounded border px-2 py-1 text-sm" value={editData.category ?? ""} onChange={(e) => setEditData({ ...editData, category: e.target.value })} />
                  </td>
                  <td className="py-2 pr-4">
                    <input className="w-20 rounded border px-2 py-1 text-sm" value={editData.unit ?? ""} onChange={(e) => setEditData({ ...editData, unit: e.target.value })} />
                  </td>
                  <td className="py-2 pr-4 text-right">
                    <input className="w-24 rounded border px-2 py-1 text-sm text-right" type="number" value={editData.unit_price ?? 0} onChange={(e) => setEditData({ ...editData, unit_price: Number(e.target.value) })} />
                  </td>
                  <td className="py-2 text-right">
                    <input className="w-20 rounded border px-2 py-1 text-sm text-right" type="number" value={editData.stock_qty ?? 0} onChange={(e) => setEditData({ ...editData, stock_qty: Number(e.target.value) })} />
                  </td>
                  <td className="py-2 flex gap-1">
                    <Button size="sm" onClick={saveEdit}>저장</Button>
                    <Button size="sm" variant="ghost" onClick={() => setEditId(null)}>취소</Button>
                  </td>
                </>
              ) : (
                <>
                  <td className="py-2 pr-4 font-medium">{p.product_name}</td>
                  <td className="py-2 pr-4">{p.category}</td>
                  <td className="py-2 pr-4">{p.unit}</td>
                  <td className="py-2 pr-4 text-right">{p.unit_price.toLocaleString()}원</td>
                  <td className="py-2 text-right font-medium">
                    {p.stock_qty}{p.unit}
                    {p.low_stock && <span className="ml-1 text-xs">⚠</span>}
                  </td>
                  <td className="py-2">
                    <Button size="sm" variant="ghost" onClick={() => startEdit(p)}>수정</Button>
                  </td>
                </>
              )}
            </tr>
          ))}
        </tbody>
      </table>

      {products.length === 0 && <p className="text-center text-sm text-muted-foreground">품목 데이터가 없습니다.</p>}
    </div>
  );
}
