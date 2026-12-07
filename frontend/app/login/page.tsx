"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth-context";
import { AlertCircle, LogIn, UserPlus } from "lucide-react";
import { AuthForm } from "@/components/auth/auth-form";

// GET /auth/callback 302s here with ?error=... on a failed email link or OAuth.
const CALLBACK_ERRORS: Record<string, string> = {
  link_invalid: "That link is invalid or has expired. Request a new one.",
};

function safeNext(value: string | null): string {
  // Only same-site paths; mirrors the backend's _safe_next.
  if (!value || !value.startsWith("/") || value.startsWith("//") || value.startsWith("/\\")) {
    return "/browse";
  }
  return value;
}

export default function LoginPage() {
  const router = useRouter();
  const { user, loading } = useAuth();
  const [nextPath, setNextPath] = useState("/browse");
  const [callbackError, setCallbackError] = useState("");

  // Already signed in: there is nothing to do here, so continue to `next`.
  useEffect(() => {
    if (loading || !user) return;
    router.replace(safeNext(new URLSearchParams(window.location.search).get("next")));
  }, [loading, user, router]);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    setNextPath(safeNext(params.get("next")));
    const error = params.get("error");
    if (error) {
      setCallbackError(CALLBACK_ERRORS[error] ?? decodeURIComponent(error));
    }
  }, []);

  return (
    <div className="mx-auto max-w-md py-12">
      <h1 className="flex items-center gap-2 text-2xl font-bold text-ink">
        <LogIn size={24} aria-hidden="true" />
        Sign in
      </h1>
      <p className="mt-1 mb-6 text-sm text-coffee">
        Sign in to negotiate prices and buy items.
      </p>

      {callbackError && (
        <p
          role="alert"
          className="mb-4 flex items-center gap-2 border border-bark bg-sand px-3 py-2 text-sm font-medium text-ink"
        >
          <AlertCircle size={16} aria-hidden="true" className="shrink-0" />
          {callbackError}
        </p>
      )}

      <AuthForm mode="login" nextPath={nextPath} />
      <p className="mt-4 text-sm text-coffee">
        No account yet?{" "}
        <Link
          href="/register"
          className="inline-flex items-center gap-1 font-semibold underline"
        >
          <UserPlus size={14} aria-hidden="true" />
          Register
        </Link>
      </p>
    </div>
  );
}
