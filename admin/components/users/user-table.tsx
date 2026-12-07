"use client";

import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { RefreshCw, Search, ShieldBan, ShieldCheck, Trash2, Users } from "lucide-react";
import { api } from "@/lib/api";
import { errorMessage } from "@/lib/errors";
import { formatDate, shortId } from "@/lib/format";
import { queryKeys } from "@/lib/query-keys";
import { useToast } from "@/lib/toast";
import type { AdminUser } from "@/lib/types";
import { Avatar } from "@/components/shared/avatar";
import { ConfirmDialog } from "@/components/shared/confirm-dialog";
import { DataTable } from "@/components/shared/data-table";
import { StatusBadge, aiTone, banTone } from "@/components/shared/status-badge";

type StatusFilter = "all" | "active" | "banned";

const STATUS_FILTERS: { value: StatusFilter; label: string }[] = [
  { value: "all", label: "All" },
  { value: "active", label: "Active" },
  { value: "banned", label: "Banned" },
];

export function UserTable() {
  const toast = useToast();
  const queryClient = useQueryClient();
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<StatusFilter>("all");
  const [banTarget, setBanTarget] = useState<AdminUser | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<AdminUser | null>(null);

  const { data, isPending, isError, error, refetch, isFetching } = useQuery({
    queryKey: queryKeys.users,
    queryFn: ({ signal }) => api<AdminUser[]>("/admin/users", { signal }),
  });

  const invalidate = () => {
    void queryClient.invalidateQueries({ queryKey: queryKeys.users });
    void queryClient.invalidateQueries({ queryKey: queryKeys.chats });
    void queryClient.invalidateQueries({ queryKey: queryKeys.summary });
  };

  const banMutation = useMutation({
    mutationFn: (input: { userId: string; isBanned: boolean }) =>
      api<{ message: string }>(`/admin/users/${encodeURIComponent(input.userId)}/ban`, {
        method: "PUT",
        body: { is_banned: input.isBanned },
      }),
    onSuccess: (_data, input) => {
      toast.add({
        title: input.isBanned ? "Buyer banned" : "Buyer unbanned",
        description: input.isBanned
          ? "They can no longer sign in or negotiate."
          : "They can sign in and negotiate again.",
        color: "success",
      });
      invalidate();
    },
    onError: (mutationError) => {
      toast.add({
        title: "Could not change the ban status",
        description: errorMessage(mutationError, "Please try again."),
        color: "error",
      });
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (userId: string) =>
      api<{ success: boolean; message?: string }>(`/admin/users/${encodeURIComponent(userId)}`, {
        method: "DELETE",
      }),
    onSuccess: () => {
      toast.add({
        title: "Buyer deleted",
        description: "Their account is gone. Orders are kept for accounting.",
        color: "success",
      });
      invalidate();
    },
    onError: (mutationError) => {
      toast.add({
        title: "Could not delete the buyer",
        description: errorMessage(mutationError, "Please try again."),
        color: "error",
      });
    },
  });

  const filtered = useMemo(() => {
    const query = search.trim().toLowerCase();
    const list = data ?? [];
    return list.filter((user) => {
      if (statusFilter === "active" && user.is_banned) return false;
      if (statusFilter === "banned" && !user.is_banned) return false;
      if (!query) return true;
      return [user.email, user.display_name, user.id].some((value) =>
        String(value ?? "").toLowerCase().includes(query),
      );
    });
  }, [data, search, statusFilter]);

  const busy = banMutation.isPending || deleteMutation.isPending;

  return (
    <div>
      <div className="mb-3 flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <label className="relative flex-1 sm:max-w-sm">
          <span className="sr-only">Search buyers</span>
          <Search
            size={15}
            aria-hidden="true"
            className="pointer-events-none absolute top-1/2 left-2.5 -translate-y-1/2 text-mocha"
          />
          <input
            className="input-base pl-8"
            placeholder="Search buyers…"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
          />
        </label>
        <div className="flex flex-wrap items-center gap-2">
          <div className="flex" role="group" aria-label="Filter by status">
            {STATUS_FILTERS.map((filter) => (
              <button
                key={filter.value}
                type="button"
                onClick={() => setStatusFilter(filter.value)}
                aria-pressed={statusFilter === filter.value}
                className={
                  statusFilter === filter.value
                    ? "border border-tan bg-bark px-2.5 py-1.5 text-xs font-semibold text-cream"
                    : "border border-tan bg-transparent px-2.5 py-1.5 text-xs font-semibold text-coffee hover:bg-sand"
                }
              >
                {filter.label}
              </button>
            ))}
          </div>
          <span className="text-xs text-coffee">
            {filtered.length} of {data?.length ?? 0}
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
          { label: "Buyer" },
          { label: "Email" },
          { label: "Status" },
          { label: "AI" },
          { label: "Joined" },
          { label: "Actions", align: "right" },
        ]}
        loading={isPending}
        error={isError ? errorMessage(error, "The server is unreachable.") : null}
        isEmpty={!isPending && !isError && filtered.length === 0}
        emptyMessage={
          (data?.length ?? 0) === 0 ? "No buyers have signed up yet." : "No buyers match."
        }
      >
        {filtered.map((user) => (
          <tr key={user.id} className={user.is_banned ? "opacity-70" : undefined}>
            <td>
              <div className="flex items-center gap-2.5">
                <Avatar src={user.avatar_url} name={user.display_name} email={user.email} size={32} />
                <div className="min-w-0">
                  <p className="truncate font-semibold text-ink">{user.display_name}</p>
                  <p className="font-mono text-xs text-coffee">{shortId(user.id)}</p>
                </div>
              </div>
            </td>
            <td className="text-xs break-all text-coffee">{user.email ?? "—"}</td>
            <td>
              <StatusBadge tone={banTone(user.is_banned)} dot>
                {user.is_banned ? "Banned" : "Active"}
              </StatusBadge>
            </td>
            <td>
              <StatusBadge tone={aiTone(user.ai_enabled)}>
                {user.ai_enabled ? "Agent" : "Paused"}
              </StatusBadge>
            </td>
            <td className="text-xs whitespace-nowrap text-coffee">{formatDate(user.created_at)}</td>
            <td>
              <div className="flex items-center justify-end gap-1.5">
                {user.is_banned ? (
                  <button
                    type="button"
                    className="btn-secondary btn-sm"
                    onClick={() => banMutation.mutate({ userId: user.id, isBanned: false })}
                    disabled={busy}
                    title="Let this buyer sign in and negotiate again"
                  >
                    <ShieldCheck size={13} aria-hidden="true" />
                    Unban
                  </button>
                ) : (
                  <button
                    type="button"
                    className="btn-secondary btn-sm"
                    onClick={() => setBanTarget(user)}
                    disabled={busy}
                    title="Block this buyer from signing in"
                  >
                    <ShieldBan size={13} aria-hidden="true" />
                    Ban
                  </button>
                )}
                <button
                  type="button"
                  className="btn-danger btn-sm"
                  onClick={() => setDeleteTarget(user)}
                  disabled={busy}
                  title="Permanently delete this account"
                >
                  <Trash2 size={13} aria-hidden="true" />
                  Delete
                </button>
              </div>
            </td>
          </tr>
        ))}
      </DataTable>

      <p className="mt-3 flex items-center gap-1.5 text-xs text-mocha">
        <Users size={13} aria-hidden="true" />
        Deleting a buyer keeps their orders for accounting.
      </p>

      <ConfirmDialog
        open={banTarget !== null}
        title="Ban this buyer?"
        description={
          banTarget
            ? `${banTarget.display_name} will no longer be able to sign in or negotiate.`
            : undefined
        }
        confirmLabel="Ban buyer"
        tone="danger"
        pending={banMutation.isPending}
        onConfirm={() => {
          if (banTarget) banMutation.mutate({ userId: banTarget.id, isBanned: true });
          setBanTarget(null);
        }}
        onClose={() => setBanTarget(null)}
      >
        <p className="text-sm text-coffee">You can undo this at any time.</p>
      </ConfirmDialog>

      <ConfirmDialog
        open={deleteTarget !== null}
        title="Permanently delete this buyer?"
        description={
          deleteTarget
            ? `${deleteTarget.display_name} (${deleteTarget.email ?? "no email"}) will be deleted forever. This cannot be undone.`
            : undefined
        }
        confirmLabel="Delete forever"
        tone="danger"
        pending={deleteMutation.isPending}
        onConfirm={() => {
          if (deleteTarget) deleteMutation.mutate(deleteTarget.id);
          setDeleteTarget(null);
        }}
        onClose={() => setDeleteTarget(null)}
      >
        <p className="text-sm text-coffee">Their orders are retained for accounting.</p>
      </ConfirmDialog>

    </div>
  );
}
