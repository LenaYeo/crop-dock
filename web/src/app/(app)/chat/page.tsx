import { MessageSquare } from "lucide-react";

export default function ChatIndexPage() {
  return (
    <div className="flex h-full flex-col items-center justify-center gap-4 text-muted-foreground">
      <MessageSquare className="size-12" />
      <h2 className="text-xl font-medium">AI 채팅</h2>
      <p className="text-sm">왼쪽에서 대화를 선택하거나 새 대화를 시작하세요.</p>
    </div>
  );
}
