"use client";

import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { queryKeys } from "@/lib/query-keys";
import type { Item } from "@/lib/types";

export function useItem(itemId: string) {
  return useQuery({
    queryKey: queryKeys.item(itemId),
    queryFn: ({ signal }) =>
      api<Item>(`/items/${encodeURIComponent(itemId)}`, { signal }),
    enabled: itemId.length > 0,
  });
}
