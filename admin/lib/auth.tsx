"use client";

// Admin session state and the /admin/auth/* calls.
// The cookie is httpOnly, so the only way to know who is signed in is
// GET /admin/auth/session on boot and after each change.

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
} from "react";
import { useQueryClient } from "@tanstack/react-query";
import { api, UNAUTHORIZED_EVENT } from "./api";
import { ApiError } from "./errors";
import type { AdminSession } from "./types";

function turnstileHeader(token?: string): Record<string, string> {
  return token ? { "X-Turnstile-Token": token } : {};
}

// POST /admin/auth/login — factor 1. Returns a short-lived pre-auth handle.
export function adminLogin(
  email: string,
  password: string,
  turnstileToken?: string,
): Promise<{ handle: string; message: string }> {
  return api<{ handle: string; message: string }>("/admin/auth/login", {
    method: "POST",
    body: { email, password },
    headers: turnstileHeader(turnstileToken),
  });
}

// POST /admin/auth/verify-2fa — factor 2. Sets admin_sid + csrf_token.
export function adminVerify2fa(
  handle: string,
  code: string,
): Promise<{ valid: boolean; email: string }> {
  return api<{ valid: boolean; email: string }>("/admin/auth/verify-2fa", {
    method: "POST",
    body: { handle, code },
  });
}

// GET /admin/auth/session — boots the guard and reissues the CSRF cookie.
export async function fetchAdminSession(): Promise<AdminSession | null> {
  try {
    return await api<AdminSession>("/admin/auth/session");
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) return null;
    // Network failure: treat as signed out rather than blocking the app.
    return null;
  }
}

// POST /admin/auth/logout — needs CSRF; safe to call without a session.
export async function adminLogout(): Promise<void> {
  await api<{ message: string }>("/admin/auth/logout", { method: "POST" });
}

interface AdminAuthState {
  admin: AdminSession | null;
  loading: boolean;
  refresh: () => Promise<AdminSession | null>;
  signOut: () => Promise<void>;
}

const AdminAuthContext = createContext<AdminAuthState | null>(null);

export function AdminProvider({ children }: { children: React.ReactNode }) {
  const queryClient = useQueryClient();
  const [admin, setAdmin] = useState<AdminSession | null>(null);
  const [loading, setLoading] = useState(true);
  const lastEmail = useRef<string | null>(null);

  const applyAdmin = useCallback(
    (next: AdminSession | null) => {
      setAdmin(next);
      const nextEmail = next?.email ?? null;
      if (lastEmail.current !== nextEmail) {
        lastEmail.current = nextEmail;
        // Every admin query is identity-scoped; never show one admin's data
        // to the next. Reset refetches queries that mounted pages observe.
        void queryClient.resetQueries();
      }
    },
    [queryClient],
  );

  const refresh = useCallback(async () => {
    const next = await fetchAdminSession();
    applyAdmin(next);
    return next;
  }, [applyAdmin]);

  useEffect(() => {
    let cancelled = false;
    fetchAdminSession().then((next) => {
      if (cancelled) return;
      applyAdmin(next);
      setLoading(false);
    });
    return () => {
      cancelled = true;
    };
  }, [applyAdmin]);

  // Any 401 from the API means the session is gone. Drop it here so the
  // console guard redirects to /login on the next render.
  useEffect(() => {
    const onUnauthorized = () => applyAdmin(null);
    window.addEventListener(UNAUTHORIZED_EVENT, onUnauthorized);
    return () => window.removeEventListener(UNAUTHORIZED_EVENT, onUnauthorized);
  }, [applyAdmin]);

  const signOut = useCallback(async () => {
    try {
      await adminLogout();
    } finally {
      // Sign out locally even when the server call fails, so the button
      // never looks dead.
      applyAdmin(null);
    }
  }, [applyAdmin]);

  return (
    <AdminAuthContext.Provider value={{ admin, loading, refresh, signOut }}>
      {children}
    </AdminAuthContext.Provider>
  );
}

export function useAdminAuth(): AdminAuthState {
  const context = useContext(AdminAuthContext);
  if (!context) throw new Error("useAdminAuth must be used inside AdminProvider");
  return context;
}
