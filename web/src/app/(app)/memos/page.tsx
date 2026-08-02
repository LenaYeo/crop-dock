"use client";

import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { type Memo, createMemo, deleteMemo, listMemos } from "@/lib/memos";

export default function MemosPage() {
  const [memos, setMemos] = useState<Memo[]>([]);
  const [title, setTitle] = useState("");
  const [content, setContent] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);

  useEffect(() => {
    listMemos().then(setMemos).catch(() => {});
  }, []);

  async function handleCreate() {
    if (!title.trim() || !content.trim()) return;
    setIsSubmitting(true);
    try {
      const memo = await createMemo(title, content);
      setMemos((prev) => [memo, ...prev]);
      setTitle("");
      setContent("");
    } catch {
      // 에러 무시
    } finally {
      setIsSubmitting(false);
    }
  }

  async function handleDelete(id: number) {
    try {
      await deleteMemo(id);
      setMemos((prev) => prev.filter((m) => m.id !== id));
    } catch {
      // 에러 무시
    }
  }

  return (
    <div className="mx-auto max-w-2xl p-6 space-y-6">
      <h1 className="text-xl font-semibold">매장 메모</h1>

      <div className="space-y-3 rounded-lg border p-4">
        <input
          type="text"
          placeholder="메모 제목"
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          className="w-full rounded border px-3 py-2 text-sm"
        />
        <textarea
          placeholder="메모 내용 (AI가 검색할 수 있는 매장 노하우, 특이사항 등)"
          value={content}
          onChange={(e) => setContent(e.target.value)}
          rows={4}
          className="w-full rounded border px-3 py-2 text-sm"
        />
        <Button onClick={handleCreate} disabled={isSubmitting || !title.trim() || !content.trim()}>
          {isSubmitting ? "저장 중..." : "메모 저장"}
        </Button>
      </div>

      <div className="space-y-3">
        {memos.map((memo) => (
          <div key={memo.id} className="flex items-start justify-between rounded-lg border p-4">
            <div>
              <p className="font-medium">{memo.title}</p>
              <p className="text-xs text-muted-foreground">{new Date(memo.created_at).toLocaleDateString("ko-KR")}</p>
            </div>
            <Button variant="ghost" size="sm" onClick={() => handleDelete(memo.id)}>
              삭제
            </Button>
          </div>
        ))}
        {memos.length === 0 && <p className="text-center text-sm text-muted-foreground">등록된 메모가 없습니다.</p>}
      </div>
    </div>
  );
}
