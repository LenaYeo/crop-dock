"use client";

import ReactMarkdown from "react-markdown";

interface ChatMessageProps {
  role: "user" | "assistant" | "tool";
  content: string | null;
}

export function ChatMessage({ role, content }: ChatMessageProps) {
  if (!content) return null;

  if (role === "user") {
    return (
      <div className="flex justify-end">
        <div className="max-w-[70%] rounded-2xl rounded-br-md bg-primary px-4 py-2 text-primary-foreground">
          <p className="text-sm whitespace-pre-wrap">{content}</p>
        </div>
      </div>
    );
  }

  if (role === "assistant") {
    return (
      <div className="flex justify-start">
        <div className="max-w-[70%] rounded-2xl rounded-bl-md bg-muted px-4 py-2">
          <div className="prose prose-sm max-w-none dark:prose-invert">
            <ReactMarkdown>{content}</ReactMarkdown>
          </div>
        </div>
      </div>
    );
  }

  // tool 메시지는 숨기거나 접힌 상태로 표시
  return null;
}
