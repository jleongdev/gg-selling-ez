"use client";

import { useEffect, useState } from "react";
import { Loader2 } from "lucide-react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { errorMessage } from "@/lib/errors";
import { orderStatusLabel } from "@/lib/format";
import { queryKeys } from "@/lib/query-keys";
import { useToast } from "@/lib/toast";

const STATUSES = [
  "pending_info",
  "confirmed",
  "shipped",
  "delivered",
  "cancelled",
  "refunded",
] as const;

export function OrderStatusSelect({
  orderId,
  status,
}: {
  orderId: string;
  status: string;
}) {
  const queryClient = useQueryClient();
  const toast = useToast();
  const [value, setValue] = useState(status);

  useEffect(() => {
    setValue(status);
  }, [status]);

  const mutation = useMutation({
    mutationFn: (next: string) =>
      api<{ message: string }>(`/admin/orders/${orderId}/status`, {
        method: "PUT",
        body: { status: next },
      }),
    onSuccess: (_data, next) => {
      toast.add({
        title: "Order status updated",
        description: `Now ${orderStatusLabel(next)}.`,
        color: "success",
      });
      void queryClient.invalidateQueries({ queryKey: queryKeys.orders });
      void queryClient.invalidateQueries({ queryKey: queryKeys.summary });
    },
    onError: (error) => {
      toast.add({
        title: "Could not update the order",
        description: errorMessage(error, "Please try again."),
        color: "error",
      });
    },
  });

  function onChange(next: string) {
    if (next === value) return;
    const previous = value;
    setValue(next);
    mutation.mutate(next, {
      onError: () => setValue(previous),
    });
  }

  return (
    <span className="inline-flex items-center gap-1">
      <select
        className="select-base w-auto py-1 text-xs"
        aria-label="Change order status"
        value={value}
        disabled={mutation.isPending}
        onChange={(event) => onChange(event.target.value)}
      >
        {STATUSES.map((option) => (
          <option key={option} value={option}>
            {orderStatusLabel(option)}
          </option>
        ))}
      </select>
      {mutation.isPending && (
        <Loader2 size={14} className="animate-spin text-coffee" aria-hidden="true" />
      )}
    </span>
  );
}
