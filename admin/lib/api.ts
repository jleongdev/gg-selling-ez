// One fetch wrapper for every admin API call.
// Cookies are always included. Mutations carry the admin CSRF header.
// A 401 anywhere tells the console guard to send the admin back to /login.

import { API_URL } from "./env";
import { readCsrfToken } from "./csrf";
import { ApiError } from "./errors";

type ApiInit = {
  method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  body?: unknown;
  // Set to false for endpoints that must not send CSRF.
  csrf?: boolean;
  headers?: Record<string, string>;
  signal?: AbortSignal;
};

const MUTATING = new Set(["POST", "PUT", "PATCH", "DELETE"]);

export const UNAUTHORIZED_EVENT = "admin:unauthorized";

export async function api<T>(path: string, init: ApiInit = {}): Promise<T> {
  const method = init.method ?? "GET";
  const headers: Record<string, string> = { ...init.headers };

  if (init.body !== undefined) {
    headers["Content-Type"] = "application/json";
  }
  if (MUTATING.has(method) && init.csrf !== false) {
    const token = readCsrfToken();
    if (token) headers["X-CSRF-Token"] = token;
  }

  const response = await fetch(`${API_URL}${path}`, {
    method,
    headers,
    credentials: "include",
    body: init.body !== undefined ? JSON.stringify(init.body) : undefined,
    signal: init.signal,
  });

  if (!response.ok) {
    let detail: unknown = null;
    try {
      const text = await response.text();
      if (text) detail = JSON.parse(text)?.detail ?? null;
    } catch {
      // Non-JSON body; the status alone is enough for the message.
    }
    if (response.status === 401 && typeof window !== "undefined") {
      window.dispatchEvent(new Event(UNAUTHORIZED_EVENT));
    }
    throw new ApiError(response.status, detail);
  }

  if (response.status === 204) return undefined as T;

  const text = await response.text();
  if (!text) return undefined as T;
  return JSON.parse(text) as T;
}
