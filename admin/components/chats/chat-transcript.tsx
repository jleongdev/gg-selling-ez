"use client";

import { useEffect, useRef } from "react";
import { useInfiniteQuery } from "@tanstack/react-query";
import { AlertCircle, ArrowUp, Loader2, MessageSquare } from "lucide-react";
import { api } from "@/lib/api";
import { cn } from "@/lib/cn";
import { errorMessage } from "@/lib/errors";
import { messageAuthor } from "@/lib/format";
import { queryKeys } from "@/lib/query-keys";
import type { ChatMessage, ChatTranscript as ChatTranscriptResponse } from "@/lib/types";
import { useDocumentVisible } from "@/lib/use-visible-poll";

const PAGE_SIZE = 30;

function MessageRow({ message }: { message: ChatMessage }) {
  const role = (message.role || "").toLowerCase();
  const source = (message.source || "").toLowerCase();

  if (role === "system" || source === "system") {
    return (
      <p className="mx-auto my-2 max-w-[90%] text-center text-xs font-medium whitespace-pre-wrap text-coffee">
        {message.content}
      </p>
    );
  }

  const isBuyer = source === "human" || role === "human" || role === "user";
  const isSeller = source === "admin" || role === "admin";

  return (
    <div className={cn("flex", isBuyer ? "justify-end" : "justify-start")}>
      <div
        className={cn(
          "max-w-[85%] rounded-lg border px-3 py-2 text-sm shadow-sm",
          isBuyer
            ? "border-coffee bg-coffee text-cream"
            : isSeller
              ? "border-[#d3c6e8] bg-[#ece6f5] text-ink"
              : "border-tan bg-sand text-ink",
        )}
      >
        <p
          className={cn(
            "mb-0.5 text-[0.65rem] font-bold tracking-wide uppercase",
            isBuyer ? "text-cream/70" : "text-coffee",
          )}
        >
          {messageAuthor(role, source)}
        </p>
        <p className="break-words whitespace-pre-wrap">{message.content}</p>
      </div>
    </div>
  );
}

export function ChatTranscript({ userId }: { userId: string }) {
  const visible = useDocumentVisible();
  const scrollRef = useRef<HTMLDivElement>(null);
  const stickToBottom = useRef(true);

  const query = useInfiniteQuery({
    queryKey: queryKeys.chat(userId),
    queryFn: ({ pageParam, signal }) =>
      api<ChatTranscriptResponse>(
        `/admin/chats/${encodeURIComponent(userId)}?limit=${PAGE_SIZE}&offset=${pageParam}`,
        { signal },
      ),
    initialPageParam: 0,
    getNextPageParam: (lastPage, allPages) =>
      lastPage.messages.length < PAGE_SIZE ? undefined : allPages.length * PAGE_SIZE,
    refetchInterval: visible ? 15_000 : false,
  });

  // Pages arrive newest-first; reverse them so the thread reads chronologically.
  const messages = query.data
    ? [...query.data.pages].reverse().flatMap((page) => page.messages)
    : [];

  useEffect(() => {
    const el = scrollRef.current;
    if (!el || !stickToBottom.current) return;
    el.scrollTop = el.scrollHeight;
  }, [messages.length]);

  function onScroll() {
    const el = scrollRef.current;
    if (!el) return;
    stickToBottom.current = el.scrollHeight - el.scrollTop - el.clientHeight < 80;
  }

  return (
    <div className="card flex h-[65vh] min-h-[24rem] flex-col overflow-hidden">
      <div
        ref={scrollRef}
        onScroll={onScroll}
        className="flex-1 space-y-2 overflow-y-auto p-4"
        aria-live="polite"
      >
        {query.hasNextPage && (
          <div className="mb-2 text-center">
            <button
              type="button"
              className="btn-secondary btn-sm"
              onClick={() => void query.fetchNextPage()}
              disabled={query.isFetchingNextPage}
            >
              {query.isFetchingNextPage ? (
                <Loader2 size={13} className="animate-spin" aria-hidden="true" />
              ) : (
                <ArrowUp size={13} aria-hidden="true" />
              )}
              Load older messages
            </button>
          </div>
        )}

        {query.isPending ? (
          <div className="flex h-full items-center justify-center gap-2 text-sm text-coffee">
            <Loader2 size={16} className="animate-spin" aria-hidden="true" />
            Loading conversation…
          </div>
        ) : query.isError ? (
          <div className="flex h-full flex-col items-center justify-center gap-1 text-center">
            <p className="flex items-center gap-2 font-semibold text-[#a23b2a]">
              <AlertCircle size={16} aria-hidden="true" />
              Could not load this conversation
            </p>
            <p className="text-sm text-coffee">
              {errorMessage(query.error, "The server is unreachable.")}
            </p>
          </div>
        ) : messages.length === 0 ? (
          <div className="flex h-full flex-col items-center justify-center gap-2 text-center text-sm text-coffee">
            <MessageSquare size={22} aria-hidden="true" className="text-mocha" />
            No messages in this conversation yet.
          </div>
        ) : (
          messages.map((message, index) => (
            <MessageRow
              key={`${index}-${message.role}-${message.source}-${message.content.slice(0, 12)}`}
              message={message}
            />
          ))
        )}
      </div>

      <div className="border-t border-tan bg-sand/40 px-4 py-2 text-[0.7rem] text-mocha">
        Read-only transcript ·{" "}
        {query.isFetching ? "Refreshing…" : visible ? "updates every 15s" : "paused in background"}
      </div>
    </div>
  );
}
