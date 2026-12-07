"use client";

import { useState } from "react";
import { Loader2, Trash2 } from "lucide-react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { errorMessage } from "@/lib/errors";
import { queryKeys } from "@/lib/query-keys";
import { useToast } from "@/lib/toast";
import { ConfirmDialog } from "@/components/shared/confirm-dialog";

export function DeleteItemButton({
  itemId,
  itemName,
}: {
  itemId: string;
  itemName: string;
}) {
  const queryClient = useQueryClient();
  const toast = useToast();
  const [open, setOpen] = useState(false);

  const mutation = useMutation({
    mutationFn: () =>
      api<{ message: string }>(`/admin/items/${itemId}`, { method: "DELETE" }),
    onSuccess: () => {
      setOpen(false);
      toast.add({
        title: "Item deleted",
        description: "The listing is hidden from the storefront.",
        color: "success",
      });
      void queryClient.invalidateQueries({ queryKey: queryKeys.items });
      void queryClient.invalidateQueries({ queryKey: queryKeys.summary });
    },
    onError: (error) => {
      toast.add({
        title: "Could not delete the item",
        description: errorMessage(error, "Please try again."),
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
        disabled={mutation.isPending}
      >
        {mutation.isPending ? (
          <Loader2 size={13} className="animate-spin" aria-hidden="true" />
        ) : (
          <Trash2 size={13} aria-hidden="true" />
        )}
        Delete
      </button>

      <ConfirmDialog
        open={open}
        title="Delete this item?"
        description={
          <>
            This soft-deletes <strong className="text-ink">{itemName}</strong> and hides it from the
            storefront. Sold items keep their order history.
          </>
        }
        confirmLabel="Delete item"
        tone="danger"
        pending={mutation.isPending}
        onConfirm={() => mutation.mutate()}
        onClose={() => setOpen(false)}
      />
    </>
  );
}
