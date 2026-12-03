"use client";

import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { queryKeys } from "@/lib/query-keys";
import type { Item } from "@/lib/types";

export function useCatalog(keyword: string) {
  return useQuery({
    queryKey: queryKeys.items(keyword),
    queryFn: async ({ signal }) => {
      const params = keyword.trim() ? `?keyword=${encodeURIComponent(keyword.trim())}` : "";
      return api<Item[]>(`/items${params}`, { signal });
    },
  });
}
