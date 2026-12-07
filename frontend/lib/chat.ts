// Chat-side API wrappers (backend/domains/negotiation/routes.py).
// Every call needs the buyer's session cookie; mutations also send CSRF.

import { api } from "./api";

export type ChatRole = "human" | "ai" | "system" | string;

export interface ChatMessage {
  role: ChatRole;
  content: string;
  source?: string;
}

export interface ChatHistoryPage {
  messages: ChatMessage[];
  has_more: boolean;
  next_offset: number;
}

// GET /chat/history/{user_id} — `offset` counts back from the newest message.
export function getChatHistory(
  userId: string,
  limit = 20,
  offset = 0,
): Promise<ChatHistoryPage> {
  const params = `?limit=${limit}&offset=${offset}`;
  return api<ChatHistoryPage>(
    `/chat/history/${encodeURIComponent(userId)}${params}`,
  );
}

// DELETE /chat/history/{user_id}
export function clearChatHistory(userId: string): Promise<{ message: string }> {
  return api<{ message: string }>(
    `/chat/history/${encodeURIComponent(userId)}`,
    { method: "DELETE" },
  );
}

// GET /chat/settings/{user_id} — false means a human has taken over.
export function getChatSettings(userId: string): Promise<{ ai_enabled: boolean }> {
  return api<{ ai_enabled: boolean }>(
    `/chat/settings/${encodeURIComponent(userId)}`,
  );
}

// GET /chat/unread — count comes from the session, not the path.
export function getUnread(): Promise<{ count: number; has_unread: boolean }> {
  return api<{ count: number; has_unread: boolean }>("/chat/unread");
}

// POST /chat/read
export function markRead(userId: string): Promise<{ read_at: string }> {
  return api<{ read_at: string }>("/chat/read", {
    method: "POST",
    body: { user_id: userId },
  });
}

// POST /chat/typing — 204, fire-and-forget.
export function sendTyping(userId: string): Promise<void> {
  return api<void>("/chat/typing", {
    method: "POST",
    body: { user_id: userId },
  });
}

// POST /payment/checkout — returns the hosted Stripe URL.
export function startCheckout(itemId: string, expectedAmountSen?: number): Promise<{ checkout_url: string }> {
  return api<{ checkout_url: string }>("/payment/checkout", {
    method: "POST",
    body: { item_id: itemId, expected_amount_sen: expectedAmountSen },
  });
}

export interface ConfirmPaymentResult {
  status?: string;
  message?: string;
}

// POST /payment/confirm-payment — fallback after the Stripe redirect in case
// the webhook is late. The backend verifies the session with Stripe; the
// query parameters are the backend contract (no credentials).
export function confirmPayment(
  itemId: string | null,
  sessionId: string | null,
): Promise<ConfirmPaymentResult> {
  const params = new URLSearchParams();
  if (itemId) params.set("item_id", itemId);
  if (sessionId) params.set("session_id", sessionId);
  return api<ConfirmPaymentResult>(`/payment/confirm-payment?${params}`, {
    method: "POST",
  });
}

export interface BuyerOrder {
  id: string;
  item_id: string;
  status: string;
}

// GET /payment/orders/user/{user_id} — the caller's own orders.
export function getMyOrders(userId: string): Promise<{ orders: BuyerOrder[] }> {
  return api<{ orders: BuyerOrder[] }>(`/payment/orders/user/${encodeURIComponent(userId)}`);
}
