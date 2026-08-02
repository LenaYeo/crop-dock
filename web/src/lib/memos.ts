import { apiFetch } from "./api";

export interface Memo {
  id: number;
  title: string;
  doc_type: string;
  created_at: string;
}

export async function createMemo(title: string, content: string): Promise<Memo> {
  return apiFetch<Memo>("/memos", {
    method: "POST",
    json: { title, content },
  });
}

export async function listMemos(): Promise<Memo[]> {
  return apiFetch<Memo[]>("/memos");
}

export async function deleteMemo(id: number): Promise<void> {
  await apiFetch(`/memos/${id}`, { method: "DELETE" });
}
