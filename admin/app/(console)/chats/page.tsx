import type { Metadata } from "next";
import { MessagesSquare } from "lucide-react";
import { ChatList } from "@/components/chats/chat-list";
import { PageHeader } from "@/components/shared/page-header";

export const metadata: Metadata = { title: "Chats" };

export default function ChatsPage() {
  return (
    <div>
      <PageHeader
        icon={MessagesSquare}
        title="Conversations"
        description="Read-only oversight of buyer conversations. The list refreshes while this tab is visible."
      />
      <ChatList />
    </div>
  );
}
