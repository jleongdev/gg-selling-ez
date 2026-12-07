"use client";

import { useState } from "react";
import { Loader2 } from "lucide-react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { errorMessage } from "@/lib/errors";
import { formatDate } from "@/lib/format";
import { queryKeys } from "@/lib/query-keys";
import { useToast } from "@/lib/toast";
import { ConfirmDialog } from "@/components/shared/confirm-dialog";
import { StatusBadge, payoutTone } from "@/components/shared/status-badge";

export function PayoutButton({
  orderId,
  status,
  paidAt,
}: {
  orderId: string;
  status: string;
  paidAt: string | null;
}) {
  const queryClient = useQueryClient();
  const toast = useToast();
  const [confirmOpen, setConfirmOpen] = useState(false);
  const isPaid = status === "paid";

  const mutation = useMutation({
    mutationFn: (next: "paid" | "pending") =>
      api(`/admin/orders/${orderId}/payout`, {
        method: "PATCH",
        body: { status: next },
      }),
    onSuccess: (_data, next) => {
      toast.add({
        title: next === "paid" ? "Payout marked paid" : "Payout moved back to pending",
        color: "success",
      });
      setConfirmOpen(false);
      void queryClient.invalidateQueries({ queryKey: queryKeys.orders });
      void queryClient.invalidateQueries({ queryKey: queryKeys.summary });
    },
    onError: (error) => {
      toast.add({
        title: "Could not update the payout",
        description: errorMessage(error, "Please try again."),
        color: "error",
      });
    },
  });

  return (
    <div className="flex flex-col items-start gap-1">
      <StatusBadge tone={payoutTone(status)} dot>
        {isPaid ? "Paid" : "Pending"}
      </StatusBadge>
      {isPaid ? (
        <div className="flex items-center gap-1.5">
          <span className="text-[0.7rem] text-mocha">{formatDate(paidAt)}</span>
          <button
            type="button"
            className="btn-ghost btn-sm px-1 py-0 text-[0.7rem]"
            disabled={mutation.isPending}
            onClick={() => setConfirmOpen(true)}
          >
            Undo
          </button>
        </div>
      ) : (
        <button
          type="button"
          className="btn-secondary btn-sm"
          disabled={mutation.isPending}
          onClick={() => mutation.mutate("paid")}
        >
          {mutation.isPending && <Loader2 size={12} className="animate-spin" aria-hidden="true" />}
          Mark paid
        </button>
      )}

      <ConfirmDialog
        open={confirmOpen}
        title="Move this payout back to pending?"
        description="The seller will show as unpaid again. Only do this if the payout did not actually happen."
        confirmLabel="Move to pending"
        tone="danger"
        pending={mutation.isPending}
        onConfirm={() => mutation.mutate("pending")}
        onClose={() => setConfirmOpen(false)}
      />
    </div>
  );
}
