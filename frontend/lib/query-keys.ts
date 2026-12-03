// Stable TanStack Query keys.

export const queryKeys = {
  items: (keyword: string) => ["items", { keyword }] as const,
  item: (itemId: string) => ["item", itemId] as const,
  session: ["session"] as const,
};
