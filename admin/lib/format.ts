// MYR, date, and label formatting for the console.

import type { OrderStatus, PayoutStatus } from "./types";

export function formatMYR(value: number | null | undefined): string {
  const amount = Number(value ?? 0);
  return `RM${(Number.isFinite(amount) ? amount : 0).toFixed(2)}`;
}

export function formatDate(iso: string | null | undefined): string {
  if (!iso) return "—";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "—";
  return date.toLocaleDateString("en-MY", { year: "numeric", month: "short", day: "numeric" });
}

export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "—";
  return date.toLocaleString("en-MY", {
    year: "numeric",
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

/** "just now", "4m ago", "3h ago", "2d ago"; falls back to a date after a week. */
export function timeAgo(iso: string | null | undefined): string {
  if (!iso) return "—";
  const then = new Date(iso).getTime();
  if (Number.isNaN(then)) return "—";
  const seconds = Math.max(0, Math.round((Date.now() - then) / 1000));
  if (seconds < 60) return "just now";
  const minutes = Math.round(seconds / 60);
  if (minutes < 60) return `${minutes}m ago`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return `${hours}h ago`;
  const days = Math.round(hours / 24);
  if (days < 7) return `${days}d ago`;
  return formatDate(iso);
}

export function shortId(id: string | null | undefined): string {
  if (!id) return "—";
  return id.length > 8 ? `${id.slice(0, 8)}…` : id;
}

export function titleCase(value: string): string {
  return value
    .split(/[\s_-]+/)
    .filter(Boolean)
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
    .join(" ");
}

export function orderStatusLabel(status: OrderStatus | string): string {
  return titleCase(status || "unknown");
}

export function payoutStatusLabel(status: PayoutStatus | string): string {
  return status === "paid" ? "Paid" : "Pending";
}

export function conditionLabel(condition: string | null | undefined): string {
  if (!condition) return "—";
  return titleCase(condition);
}

export function initials(name: string | null | undefined, email?: string | null): string {
  const source = (name || email || "?").trim();
  const words = source.split(/\s+/).filter(Boolean);
  if (words.length >= 2) return (words[0][0] + words[1][0]).toUpperCase();
  return source.slice(0, 2).toUpperCase();
}

/** Human-friendly label for a chat message author. */
export function messageAuthor(role: string, source: string): string {
  if (source === "admin" || role === "admin") return "Seller";
  if (source === "system" || role === "system") return "System";
  if (source === "human" || role === "human" || role === "user") return "Buyer";
  return "AI agent";
}
