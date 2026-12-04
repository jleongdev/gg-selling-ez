"use client";

import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { mockItemsForKeyword } from "@/lib/mock-items";
import { queryKeys } from "@/lib/query-keys";
import type { Item } from "@/lib/types";

export function useCatalog(keyword: string) {
  return useQuery({
    queryKey: queryKeys.items(keyword),
    queryFn: async ({ signal }) => {
      const params = keyword.trim() ? `?keyword=${encodeURIComponent(keyword.trim())}` : "";
      const items = await api<Item[]>(`/items${params}`, { signal });
      // mock return if no item in database (TODO: remove afterwards)
      if (items.length === 0) return mockItemsForKeyword(keyword);
      return items;
    },
  });
}
