"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Button } from "@/components/ui/button";
import { Plus, MessageSquare, Trash2 } from "lucide-react";
import { type Conversation, createConversation, deleteConversation, listConversations } from "@/lib/chat";
import { useRouter } from "next/navigation";
import { cn } from "@/lib/utils";

export function ConversationList() {
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const pathname = usePathname();
  const router = useRouter();

  useEffect(() => {
    listConversations().then(setConversations).catch(() => {});
  }, [pathname]);

  async function handleNew() {
    const conv = await createConversation();
    setConversations((prev) => [conv, ...prev]);
    router.push(`/chat/${conv.id}`);
  }

  return (
    <div className="flex h-full w-64 flex-col border-r bg-muted/20">
      <div className="flex items-center justify-between p-3">
        <span className="text-sm font-medium">대화 목록</span>
        <Button variant="ghost" size="icon" onClick={handleNew}>
          <Plus className="size-4" />
        </Button>
      </div>
      <div className="flex-1 overflow-y-auto">
        {conversations.map((conv) => {
          const active = pathname === `/chat/${conv.id}`;
          return (
            <div
              key={conv.id}
              className={cn(
                "group flex items-center gap-2 px-3 py-2 text-sm transition-colors",
                active ? "bg-primary/10 text-primary" : "text-muted-foreground hover:bg-muted",
              )}
            >
              <Link href={`/chat/${conv.id}`} className="flex min-w-0 flex-1 items-center gap-2">
                <MessageSquare className="size-3.5 shrink-0" />
                <span className="truncate">{conv.title ?? "새 대화"}</span>
              </Link>
              <button
                onClick={async (e) => {
                  e.stopPropagation();
                  await deleteConversation(conv.id);
                  setConversations((prev) => prev.filter((c) => c.id !== conv.id));
                  if (active) router.push("/chat");
                }}
                className="shrink-0 opacity-0 group-hover:opacity-100 transition-opacity text-muted-foreground hover:text-destructive"
              >
                <Trash2 className="size-3.5" />
              </button>
            </div>
          );
        })}
        {conversations.length === 0 && (
          <p className="p-3 text-center text-xs text-muted-foreground">대화가 없습니다</p>
        )}
      </div>
    </div>
  );
}
