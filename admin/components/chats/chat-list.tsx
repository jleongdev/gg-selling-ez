"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { MessagesSquare, RefreshCw, Search } from "lucide-react";
import { api } from "@/lib/api";
import { errorMessage } from "@/lib/errors";
import { formatDateTime, timeAgo } from "@/lib/format";
import { queryKeys } from "@/lib/query-keys";
import type { ChatSummary } from "@/lib/types";
import { useDocumentVisible } from "@/lib/use-visible-poll";
import { Avatar } from "@/components/shared/avatar";
import { DataTable } from "@/components/shared/data-table";
import { StatusBadge, aiTone, banTone } from "@/components/shared/status-badge";

function authorLabel(role: string): string {
  switch (role) {
    case "human":
    case "user":
      return "Buyer";
    case "admin":
      return "Seller";
    case "system":
      return "System";
    case "ai":
    case "assistant":
      return "AI";
    default:
      return "";
  }
}

export function ChatList() {
  const visible = useDocumentVisible();
  const { data, isPending, isError, error, refetch, isFetching } = useQuery({
    queryKey: queryKeys.chats,
    queryFn: ({ signal }) => api<ChatSummary[]>("/admin/chats", { signal }),
    refetchInterval: visible ? 12_000 : false,
  });

  const [search, setSearch] = useState("");
  const [aiFilter, setAiFilter] = useState<"all" | "active" | "paused">("all");
  const [sort, setSort] = useState<"recent" | "messages" | "name">("recent");

  const chats = useMemo(() => {
    const query = search.trim().toLowerCase();
    const list = (data ?? []).filter((chat) => {
      if (aiFilter === "active" && !chat.ai_enabled) return false;
      if (aiFilter === "paused" && chat.ai_enabled) return false;
      if (!query) return true;
      return [chat.display_name, chat.email, chat.last_message].some((value) =>
        String(value ?? "").toLowerCase().includes(query),
      );
    });

    return list.sort((a, b) => {
      if (sort === "messages") return b.message_count - a.message_count;
      if (sort === "name") return a.display_name.localeCompare(b.display_name);
      return String(b.last_activity ?? "").localeCompare(String(a.last_activity ?? ""));
    });
  }, [data, search, aiFilter, sort]);

  return (
    <div>
      <div className="mb-3 flex flex-col gap-2 lg:flex-row lg:items-center lg:justify-between">
        <div className="flex flex-1 flex-col gap-2 sm:flex-row sm:items-center">
          <label className="relative flex-1 sm:max-w-xs">
            <span className="sr-only">Search conversations</span>
            <Search
              size={15}
              aria-hidden="true"
              className="pointer-events-none absolute top-1/2 left-2.5 -translate-y-1/2 text-mocha"
            />
            <input
              className="input-base pl-8"
              placeholder="Search name or message…"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
            />
          </label>
          <select
            className="select-base sm:w-40"
            aria-label="Filter by AI status"
            value={aiFilter}
            onChange={(event) => setAiFilter(event.target.value as typeof aiFilter)}
          >
            <option value="all">All conversations</option>
            <option value="active">AI active</option>
            <option value="paused">Human takeover</option>
          </select>
          <select
            className="select-base sm:w-40"
            aria-label="Sort conversations"
            value={sort}
            onChange={(event) => setSort(event.target.value as typeof sort)}
          >
            <option value="recent">Recent activity</option>
            <option value="messages">Most messages</option>
            <option value="name">Name</option>
          </select>
        </div>

        <div className="flex items-center gap-2">
          <span className="inline-flex items-center gap-1.5 text-xs text-coffee">
            <span
              className={`h-1.5 w-1.5 rounded-full ${visible ? "bg-[#3f6b3a]" : "bg-mocha"}`}
              aria-hidden="true"
            />
            {visible ? "Live · every 12s" : "Paused"}
          </span>
          <button
            type="button"
            className="btn-secondary btn-sm"
            onClick={() => void refetch()}
            disabled={isFetching}
          >
            <RefreshCw size={13} className={isFetching ? "animate-spin" : ""} aria-hidden="true" />
            Refresh
          </button>
        </div>
      </div>

      <DataTable
        columns={[
          { label: "Conversation" },
          { label: "Last message" },
          { label: "Messages", align: "right" },
          { label: "AI" },
          { label: "Last activity" },
          { label: "Open" },
        ]}
        loading={isPending}
        error={isError ? errorMessage(error, "The server is unreachable.") : null}
        isEmpty={!isPending && !isError && chats.length === 0}
        emptyMessage={
          (data?.length ?? 0) === 0
            ? "No conversations yet. They appear after a buyer chats."
            : "No conversations match these filters."
        }
      >
        {chats.map((chat) => (
          <tr key={chat.user_id}>
            <td>
              <Link
                href={`/chats/${encodeURIComponent(chat.user_id)}`}
                className="group flex items-center gap-2.5"
              >
                <Avatar
                  src={chat.avatar_url}
                  name={chat.display_name}
                  email={chat.email}
                  size={34}
                />
                <div className="min-w-0">
                  <p className="max-w-[16rem] truncate font-semibold text-ink group-hover:underline">
                    {chat.display_name || "Unknown buyer"}
                  </p>
                  <p className="max-w-[16rem] truncate text-xs text-coffee">
                    {chat.email || chat.user_id.slice(0, 8)}
                  </p>
                  {chat.is_banned && (
                    <StatusBadge tone={banTone(true)} className="mt-1">
                      Banned
                    </StatusBadge>
                  )}
                </div>
              </Link>
            </td>
            <td>
              <p className="max-w-[22rem] truncate text-sm text-coffee" title={chat.last_message}>
                {chat.last_message ? (
                  <>
                    <span className="font-semibold text-ink">{authorLabel(chat.last_role)}:</span>{" "}
                    {chat.last_message}
                  </>
                ) : (
                  "No messages"
                )}
              </p>
            </td>
            <td className="text-right text-ink">{chat.message_count}</td>
            <td>
              <StatusBadge tone={aiTone(chat.ai_enabled)} dot>
                {chat.ai_enabled ? "AI active" : "Human takeover"}
              </StatusBadge>
            </td>
            <td
              className="text-xs whitespace-nowrap text-coffee"
              title={formatDateTime(chat.last_activity)}
            >
              {timeAgo(chat.last_activity)}
            </td>
            <td>
              <Link
                href={`/chats/${encodeURIComponent(chat.user_id)}`}
                className="btn-secondary btn-sm inline-flex items-center gap-1"
              >
                <MessagesSquare size={13} aria-hidden="true" />
                Open
              </Link>
            </td>
          </tr>
        ))}
      </DataTable>
    </div>
  );
}
