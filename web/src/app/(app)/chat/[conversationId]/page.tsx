"use client";

import { useEffect, useRef, useState, use } from "react";
import { ChatMessage } from "@/components/chat-message";
import { ChatInput } from "@/components/chat-input";
import { ToolResultCard } from "@/components/tool-result-card";
import { type ChatMessage as ChatMessageType, getMessages, sendMessageSSE, deleteMessage } from "@/lib/chat";
import { Trash2 } from "lucide-react";

interface ToolResult {
  id: string;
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
  const streamingRef = useRef("");

  useEffect(() => {
    getMessages(convId).then(setMessages).catch(() => {});
  }, [convId]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, streamingContent, toolResults]);

  async function handleSend(content: string) {
    const userMsg: ChatMessageType = {
      id: crypto.randomUUID(),
      role: "user",
      content,
      created_at: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, userMsg]);
    setIsStreaming(true);
    setStreamingContent("");
    streamingRef.current = "";
    setToolResults([]);

    try {
      await sendMessageSSE(
        convId,
        content,
        (chunk) => {
          streamingRef.current += chunk;
          setStreamingContent(streamingRef.current);
        },
        (_name, _args) => {
          // tool_call 이벤트: UI에서는 결과를 기다림
        },
        (name, result) => {
          setToolResults((prev) => [...prev, { id: crypto.randomUUID(), toolName: name, result }]);
        },
        () => {
          if (streamingRef.current) {
            const assistantMsg: ChatMessageType = {
              id: crypto.randomUUID(),
              role: "assistant",
              content: streamingRef.current,
              created_at: new Date().toISOString(),
            };
            setMessages((msgs) => [...msgs, assistantMsg]);
          }
          streamingRef.current = "";
          setStreamingContent("");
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
            <div key={msg.id} className="group relative">
              <ChatMessage role={msg.role as "user" | "assistant"} content={msg.content} />
              {typeof msg.id === "number" && (
                <button
                  onClick={async () => {
                    await deleteMessage(convId, msg.id as number);
                    setMessages((prev) => prev.filter((m) => m.id !== msg.id));
                  }}
                  className="absolute top-1 right-1 opacity-0 group-hover:opacity-100 transition-opacity p-1 rounded hover:bg-destructive/10 text-muted-foreground hover:text-destructive"
                >
                  <Trash2 className="size-3.5" />
                </button>
              )}
            </div>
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
