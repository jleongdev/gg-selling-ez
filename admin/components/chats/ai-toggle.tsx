"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bot, Loader2, UserRound } from "lucide-react";
import { api } from "@/lib/api";
import { errorMessage } from "@/lib/errors";
import { queryKeys } from "@/lib/query-keys";
import { useToast } from "@/lib/toast";
import type { AiStatus } from "@/lib/types";
import { StatusBadge, aiTone } from "@/components/shared/status-badge";

export function AiToggle({
  userId,
  fallbackEnabled,
}: {
  userId: string;
  fallbackEnabled: boolean;
}) {
  const queryClient = useQueryClient();
  const toast = useToast();

  const aiQuery = useQuery({
    queryKey: queryKeys.ai(userId),
    queryFn: ({ signal }) =>
      api<AiStatus>(`/admin/users/${encodeURIComponent(userId)}/ai`, { signal }),
    enabled: Boolean(userId),
  });

  const enabled = aiQuery.data?.ai_enabled ?? fallbackEnabled;

  const mutation = useMutation({
    mutationFn: (next: boolean) =>
      api<{ message: string }>(`/admin/users/${encodeURIComponent(userId)}/ai`, {
        method: "PUT",
        body: { ai_enabled: next },
      }),
    onSuccess: (_data, next) => {
      toast.add({
        title: next ? "AI resumed" : "Human takeover enabled",
        description: next
          ? "The agent will answer this buyer again."
          : "The agent is paused. A system notice was posted in the chat.",
        color: "success",
      });
      void queryClient.invalidateQueries({ queryKey: queryKeys.ai(userId) });
      void queryClient.invalidateQueries({ queryKey: queryKeys.chats });
      void queryClient.invalidateQueries({ queryKey: queryKeys.chat(userId) });
    },
    onError: (error) => {
      toast.add({
        title: "Could not change the AI setting",
        description: errorMessage(error, "Please try again."),
        color: "error",
      });
    },
  });

  return (
    <div className="flex flex-wrap items-center gap-2">
      <StatusBadge tone={aiTone(enabled)} dot>
        {enabled ? "AI active" : "Human takeover"}
      </StatusBadge>
      <button
        type="button"
        onClick={() => mutation.mutate(!enabled)}
        disabled={mutation.isPending || aiQuery.isPending}
        className={enabled ? "btn-secondary btn-sm" : "btn-primary btn-sm"}
        title={
          enabled
            ? "Pause the agent and post a system notice in the chat"
            : "Let the agent answer this buyer again"
        }
      >
        {mutation.isPending ? (
          <Loader2 size={13} className="animate-spin" aria-hidden="true" />
        ) : enabled ? (
          <UserRound size={13} aria-hidden="true" />
        ) : (
          <Bot size={13} aria-hidden="true" />
        )}
        {enabled ? "Take over" : "Resume AI"}
      </button>
    </div>
  );
}
