"use client";

import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { mockItemById } from "@/lib/mock-items";
import { queryKeys } from "@/lib/query-keys";
import type { Item } from "@/lib/types";

export function useItem(itemId: string) {
  return useQuery({
    queryKey: queryKeys.item(itemId),
    queryFn: async ({ signal }) => {
      try {
        return await api<Item>(`/items/${encodeURIComponent(itemId)}`, { signal });
      } catch (error) {
        // Sellers cannot create items yet, so real ids do not exist. Fall back
        // to the mock catalogue; drop this once listings are live.
        const fallback = mockItemById(itemId);
        if (fallback) return fallback;
        throw error;
      }
    },
    enabled: itemId.length > 0,
  });
}
