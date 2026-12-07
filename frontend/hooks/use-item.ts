"use client";

import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { queryKeys } from "@/lib/query-keys";
import type { Item } from "@/lib/types";
import { useAuth } from "@/lib/auth-context";

export function useItem(itemId: string, watchPrice = false) {
  const { user } = useAuth();
  return useQuery({
    queryKey: queryKeys.item(itemId, user?.id ?? null),
    queryFn: ({ signal }) =>
      api<Item>(`/items/${encodeURIComponent(itemId)}`, { signal }),
    enabled: itemId.length > 0,
    refetchOnWindowFocus: watchPrice ? "always" : false,
    refetchInterval: (query) =>
      watchPrice && query.state.data?.discounted_price != null ? 15_000 : false,
  });
}
