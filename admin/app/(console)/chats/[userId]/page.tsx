import type { Metadata } from "next";
import { ChatDetail } from "@/components/chats/chat-detail";

export const metadata: Metadata = { title: "Conversation" };

export default async function ChatTranscriptPage({
  params,
}: {
  params: Promise<{ userId: string }>;
}) {
  const { userId } = await params;
  return <ChatDetail userId={userId} />;
}
