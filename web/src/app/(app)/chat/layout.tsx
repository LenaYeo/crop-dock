import { ConversationList } from "@/components/conversation-list";

export default function ChatLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex h-full">
      <ConversationList />
      <div className="flex-1">{children}</div>
    </div>
  );
}
