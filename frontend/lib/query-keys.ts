// Stable TanStack Query keys.

export const queryKeys = {
  items: (keyword: string) => ["items", { keyword }] as const,
  item: (itemId: string, buyerId: string | null) => ["item", itemId, buyerId] as const,
  session: ["session"] as const,
};
