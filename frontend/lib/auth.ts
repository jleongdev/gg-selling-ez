// Buyer auth calls — thin wrappers over the FastAPI /auth/* routes.
// Session state lives in an httpOnly `nl_sid` cookie set by the API;
// this module never sees or stores a token.
//
// Backend contract (backend/domains/identity/auth_routes.py):
//   POST /auth/login           {email, password}  -> {user}          | 401 | 429
//   POST /auth/register        {email, password}  -> {confirmation_sent: true}
//   POST /auth/logout          (CSRF)             -> {message}
//   GET  /auth/session                            -> {user}          | 401
//   POST /auth/password/forgot {email}            -> {sent: true}    | 429
//   POST /auth/password/reset  {new_password}     -> {updated, at}   | 401/403
// Login/register/forgot are Turnstile-gated in production; the token goes in
// the X-Turnstile-Token header.

import { api } from "./api";
import { ApiError } from "./errors";
import type { SessionUser } from "./types";

function turnstileHeader(token?: string): Record<string, string> {
  return token ? { "X-Turnstile-Token": token } : {};
}

// GET /auth/session — the boot call and route guard. 401 means anonymous.
export async function fetchSession(): Promise<SessionUser | null> {
  try {
    const data = await api<{ user: SessionUser }>("/auth/session");
    return data.user;
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) return null;
    // Network failure: treat as anonymous rather than blocking the whole app.
    return null;
  }
}

// POST /auth/login — sets nl_sid + nl_csrf cookies.
export async function login(
  email: string,
  password: string,
  turnstileToken?: string,
): Promise<SessionUser> {
  const data = await api<{ user: SessionUser }>("/auth/login", {
    method: "POST",
    body: { email, password },
    headers: turnstileHeader(turnstileToken),
  });
  return data.user;
}

// POST /auth/register — no session is opened; the user must confirm by email.
export async function register(
  email: string,
  password: string,
  turnstileToken?: string,
): Promise<void> {
  await api<{ confirmation_sent: boolean }>("/auth/register", {
    method: "POST",
    body: { email, password },
    headers: turnstileHeader(turnstileToken),
  });
}

// POST /auth/logout — needs CSRF; safe to call without a session.
export async function logout(): Promise<void> {
  await api<{ message: string }>("/auth/logout", { method: "POST" });
}

// POST /auth/password/forgot — always answers "sent" (no account enumeration).
export async function requestPasswordReset(
  email: string,
  turnstileToken?: string,
): Promise<void> {
  await api<{ sent: boolean }>("/auth/password/forgot", {
    method: "POST",
    body: { email },
    headers: turnstileHeader(turnstileToken),
  });
}

// POST /auth/password/reset — only valid with the recovery session that
// GET /auth/callback established from the emailed link. 403 otherwise.
export async function resetPassword(newPassword: string): Promise<void> {
  await api<{ updated: boolean; at: number }>("/auth/password/reset", {
    method: "POST",
    body: { new_password: newPassword },
  });
}
