// Stable TanStack Query keys.

export const queryKeys = {
  session: ["admin", "session"] as const,
  summary: ["admin", "summary"] as const,
  orders: ["admin", "orders"] as const,
  sellers: ["admin", "sellers"] as const,
  items: ["admin", "items"] as const,
  users: ["admin", "users"] as const,
  chats: ["admin", "chats"] as const,
  chat: (userId: string) => ["admin", "chats", userId] as const,
  ai: (userId: string) => ["admin", "users", userId, "ai"] as const,
};
