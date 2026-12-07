"use client";

// Session state for the storefront. The cookie is httpOnly, so the only way to
// know who is signed in is GET /auth/session on boot and after each change.

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
} from "react";
import { useQueryClient } from "@tanstack/react-query";
import { fetchSession, logout as apiLogout } from "./auth";
import type { SessionUser } from "./types";

interface AuthState {
  user: SessionUser | null;
  loading: boolean;
  refresh: () => Promise<SessionUser | null>;
  signOut: () => Promise<void>;
}

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const queryClient = useQueryClient();
  const [user, setUser] = useState<SessionUser | null>(null);
  const [loading, setLoading] = useState(true);
  const lastUserId = useRef<string | null>(null);

  const applyUser = useCallback(
    (next: SessionUser | null) => {
      setUser(next);
      const nextId = next?.id ?? null;
      if (lastUserId.current !== nextId) {
        lastUserId.current = nextId;
        // Item payloads carry identity-scoped fields (discounted_price), so a
        // cached catalogue must never survive a change of identity. Reset,
        // not clear(): clear() drops queries that mounted pages still observe,
        // which left them on "Loading…" forever when the session resolved
        // while their first fetch was in flight. Reset refetches them.
        void queryClient.resetQueries();
      }
    },
    [queryClient],
  );

  const refresh = useCallback(async () => {
    const next = await fetchSession();
    applyUser(next);
    return next;
  }, [applyUser]);

  useEffect(() => {
    let cancelled = false;
    fetchSession().then((next) => {
      if (cancelled) return;
      applyUser(next);
      setLoading(false);
    });
    return () => {
      cancelled = true;
    };
  }, [applyUser]);

  const signOut = useCallback(async () => {
    try {
      await apiLogout();
    } finally {
      // Sign out locally even when the server call fails, so the button
      // never looks dead.
      applyUser(null);
    }
  }, [applyUser]);

  return (
    <AuthContext.Provider value={{ user, loading, refresh, signOut }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthState {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used inside AuthProvider") // i18n-ignore: developer error;
  }
  return context;
}
