"use client";

import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { queryKeys } from "@/lib/query-keys";
import type { Item } from "@/lib/types";

// Only real listings: mock items cannot be negotiated or paid for, because the
// backend has no row for them.
export function useCatalog(keyword: string) {
  return useQuery({
    queryKey: queryKeys.items(keyword),
    queryFn: ({ signal }) => {
      const params = keyword.trim() ? `?keyword=${encodeURIComponent(keyword.trim())}` : "";
      return api<Item[]>(`/items${params}`, { signal });
    },
  });
}
