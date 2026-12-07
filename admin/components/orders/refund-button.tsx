"use client";

import { useState } from "react";
import { Loader2, RotateCcw } from "lucide-react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { errorMessage } from "@/lib/errors";
import { formatMYR } from "@/lib/format";
import { queryKeys } from "@/lib/query-keys";
import { useToast } from "@/lib/toast";
import { ConfirmDialog } from "@/components/shared/confirm-dialog";

interface RefundResult {
  success: boolean;
  refund_id?: string;
  amount_refunded?: number | null;
  db_sync_warning?: string;
}

export function RefundButton({
  itemId,
  itemName,
}: {
  itemId: string | null;
  itemName: string | null;
}) {
  const queryClient = useQueryClient();
  const toast = useToast();
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState("requested_by_customer");

  const mutation = useMutation({
    mutationFn: () => {
      const query = reason ? `?reason=${encodeURIComponent(reason)}` : "";
      return api<RefundResult>(`/admin/orders/refund/${itemId}${query}`, { method: "POST" });
    },
    onSuccess: (result) => {
      setOpen(false);
      toast.add({
        title: "Refund processed",
        description: result.refund_id
          ? `Stripe refund ${result.refund_id}${result.amount_refunded != null ? ` · ${formatMYR(result.amount_refunded)}` : ""}. The item is available again.`
          : "The item is available again.",
        color: "success",
      });
      if (result.db_sync_warning) {
        toast.add({
          title: "Database sync incomplete",
          description: result.db_sync_warning,
          color: "error",
          duration: 0,
        });
      }
      void queryClient.invalidateQueries({ queryKey: queryKeys.orders });
      void queryClient.invalidateQueries({ queryKey: queryKeys.items });
      void queryClient.invalidateQueries({ queryKey: queryKeys.summary });
    },
    onError: (error) => {
      toast.add({
        title: "Refund failed",
        description: errorMessage(error, "Stripe did not accept the refund."),
        color: "error",
      });
    },
  });

  return (
    <>
      <button
        type="button"
        className="btn-ghost btn-sm inline-flex items-center gap-1 px-1.5 text-[#a23b2a]"
        onClick={() => setOpen(true)}
        disabled={!itemId || mutation.isPending}
        title={itemId ? "Refund this item" : "This order has no linked item"}
      >
        {mutation.isPending ? (
          <Loader2 size={13} className="animate-spin" aria-hidden="true" />
        ) : (
          <RotateCcw size={13} aria-hidden="true" />
        )}
        Refund
      </button>

      <ConfirmDialog
        open={open}
        title="Refund this item?"
        description={
          <>
            This refunds the buyer in Stripe and returns{" "}
            <strong className="text-ink">{itemName || "the item"}</strong> to the catalogue. This
            cannot be undone from the console.
          </>
        }
        confirmLabel="Refund in Stripe"
        tone="danger"
        pending={mutation.isPending}
        onConfirm={() => mutation.mutate()}
        onClose={() => setOpen(false)}
      >
        <label className="block">
          <span className="mb-1 block text-sm font-semibold text-ink">Reason</span>
          <select
            className="select-base"
            value={reason}
            onChange={(event) => setReason(event.target.value)}
            disabled={mutation.isPending}
          >
            <option value="requested_by_customer">Requested by customer</option>
            <option value="duplicate">Duplicate</option>
            <option value="fraudulent">Fraudulent</option>
          </select>
        </label>
      </ConfirmDialog>
    </>
  );
}
