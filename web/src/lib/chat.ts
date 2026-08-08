import { apiFetch } from "./api";

export interface Conversation {
  id: number;
  title: string | null;
  updated_at: string;
}

export interface ChatMessage {
  id: number | string;
  role: "user" | "assistant" | "tool";
  content: string | null;
  tool_calls?: Record<string, unknown> | null;
  tool_call_id?: string | null;
  created_at: string;
}

export async function createConversation(title?: string): Promise<Conversation> {
  return apiFetch<Conversation>("/chat/conversations", {
    method: "POST",
    json: { title: title ?? null },
  });
}

export async function listConversations(): Promise<Conversation[]> {
  return apiFetch<Conversation[]>("/chat/conversations");
}

export async function getMessages(conversationId: number): Promise<ChatMessage[]> {
  return apiFetch<ChatMessage[]>(`/chat/conversations/${conversationId}/messages`);
}

export async function deleteConversation(conversationId: number): Promise<void> {
  return apiFetch(`/chat/conversations/${conversationId}`, { method: "DELETE" });
}

export async function deleteMessage(conversationId: number, messageId: number): Promise<void> {
  return apiFetch(`/chat/conversations/${conversationId}/messages/${messageId}`, { method: "DELETE" });
}

export async function sendMessageSSE(
  conversationId: number,
  content: string,
  onChunk: (text: string) => void,
  onToolCall?: (name: string, args: Record<string, unknown>) => void,
  onToolResult?: (name: string, result: unknown) => void,
  onDone?: () => void,
): Promise<void> {
  const token = typeof window !== "undefined" ? localStorage.getItem("access_token") : null;
  const apiBase = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

  const resp = await fetch(`${apiBase}/chat/conversations/${conversationId}/messages`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: JSON.stringify({ content }),
  });

  if (!resp.ok) {
    throw new Error("메시지 전송 실패");
  }

  const reader = resp.body?.getReader();
  if (!reader) return;

  const decoder = new TextDecoder();
  let buffer = "";
  let currentEvent = "message";
  let doneReceived = false;

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop() ?? "";

    for (const line of lines) {
      if (line.startsWith("event: ")) {
        currentEvent = line.slice(7).trim();
      } else if (line.startsWith("data: ")) {
        const data = line.slice(6);
        try {
          const parsed = JSON.parse(data);
          if (currentEvent === "tool_call" && onToolCall) {
            onToolCall(parsed.name, parsed.arguments);
          } else if (currentEvent === "tool_result" && onToolResult) {
            onToolResult(parsed.name, parsed.result);
          } else if (currentEvent === "done") {
            doneReceived = true;
            onDone?.();
          } else if (parsed.content) {
            onChunk(parsed.content);
          }
        } catch {
          // 파싱 실패 무시
        }
        currentEvent = "message";
      }
    }
  }
  if (!doneReceived) onDone?.();
}
