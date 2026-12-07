"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { ArrowLeft } from "lucide-react";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { queryKeys } from "@/lib/query-keys";
import type { ChatSummary } from "@/lib/types";
import { Avatar } from "@/components/shared/avatar";
import { StatusBadge, banTone } from "@/components/shared/status-badge";
import { AiToggle } from "./ai-toggle";
import { ChatTranscript } from "./chat-transcript";

export function ChatDetail({ userId }: { userId: string }) {
  const chatsQuery = useQuery({
    queryKey: queryKeys.chats,
    queryFn: ({ signal }) => api<ChatSummary[]>("/admin/chats", { signal }),
  });

  const summary = chatsQuery.data?.find((chat) => chat.user_id === userId);
  const name = summary?.display_name || `Buyer ${userId.slice(0, 8)}`;

  return (
    <div>
      <Link
        href="/chats"
        className="inline-flex items-center gap-1.5 text-sm font-semibold text-coffee hover:text-ink"
      >
        <ArrowLeft size={15} aria-hidden="true" />
        All conversations
      </Link>

      <div className="mt-2 mb-3 flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div className="flex items-center gap-3">
          <Avatar src={summary?.avatar_url} name={name} email={summary?.email} size={44} />
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="truncate text-xl font-bold text-ink">{name}</h1>
              {summary?.is_banned && (
                <StatusBadge tone={banTone(true)}>Banned</StatusBadge>
              )}
            </div>
            <p className="truncate text-sm text-coffee">{summary?.email || userId}</p>
            <p className="text-xs text-mocha">
              Joined {formatDate(summary?.created_at)} · {summary?.message_count ?? 0} messages
            </p>
          </div>
        </div>

        <AiToggle userId={userId} fallbackEnabled={summary?.ai_enabled ?? true} />
      </div>

      <p className="mb-3 text-xs text-mocha">
        The transcript is read-only. Turning AI off posts a system notice in the buyer’s chat and
        holds the agent until you resume it.
      </p>

      <ChatTranscript userId={userId} />
    </div>
  );
}
