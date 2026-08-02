"use client";

import { useEffect, useRef, useState, use } from "react";
import { ChatMessage } from "@/components/chat-message";
import { ChatInput } from "@/components/chat-input";
import { ToolResultCard } from "@/components/tool-result-card";
import { type ChatMessage as ChatMessageType, getMessages, sendMessageSSE } from "@/lib/chat";

interface ToolResult {
  id: number;
  toolName: string;
  result: unknown;
}

export default function ChatConversationPage({ params }: { params: Promise<{ conversationId: string }> }) {
  const { conversationId } = use(params);
  const convId = Number(conversationId);

  const [messages, setMessages] = useState<ChatMessageType[]>([]);
  const [streamingContent, setStreamingContent] = useState("");
  const [isStreaming, setIsStreaming] = useState(false);
  const [toolResults, setToolResults] = useState<ToolResult[]>([]);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    getMessages(convId).then(setMessages).catch(() => {});
  }, [convId]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, streamingContent, toolResults]);

  async function handleSend(content: string) {
    const userMsg: ChatMessageType = {
      id: Date.now(),
      role: "user",
      content,
      created_at: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, userMsg]);
    setIsStreaming(true);
    setStreamingContent("");
    setToolResults([]);

    try {
      await sendMessageSSE(
        convId,
        content,
        (chunk) => {
          setStreamingContent((prev) => prev + chunk);
        },
        (_name, _args) => {
          // tool_call 이벤트: UI에서는 결과를 기다림
        },
        (name, result) => {
          setToolResults((prev) => [...prev, { id: Date.now(), toolName: name, result }]);
        },
        () => {
          setStreamingContent((prev) => {
            if (prev) {
              const assistantMsg: ChatMessageType = {
                id: Date.now() + 1,
                role: "assistant",
                content: prev,
                created_at: new Date().toISOString(),
              };
              setMessages((msgs) => [...msgs, assistantMsg]);
            }
            return "";
          });
          setToolResults([]);
          setIsStreaming(false);
        },
      );
    } catch {
      setIsStreaming(false);
      setStreamingContent("");
      setToolResults([]);
    }
  }

  return (
    <div className="flex h-full flex-col">
      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        {messages
          .filter((m) => m.role !== "tool")
          .map((msg) => (
            <ChatMessage key={msg.id} role={msg.role as "user" | "assistant"} content={msg.content} />
          ))}
        {toolResults.map((tr) => (
          <ToolResultCard key={tr.id} toolName={tr.toolName} result={tr.result} />
        ))}
        {streamingContent && <ChatMessage role="assistant" content={streamingContent} />}
        <div ref={bottomRef} />
      </div>
      <ChatInput onSend={handleSend} disabled={isStreaming} />
    </div>
  );
}
