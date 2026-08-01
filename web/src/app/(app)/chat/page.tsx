import { MessageSquare } from "lucide-react";

export default function ChatPage() {
  return (
    <div className="flex h-full flex-col items-center justify-center gap-4 text-muted-foreground">
      <MessageSquare className="size-12" />
      <h2 className="text-xl font-medium">AI 채팅</h2>
      <p className="text-sm">Phase 2에서 구현 예정입니다.</p>
    </div>
  );
}
