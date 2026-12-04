"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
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
  const [nextPath, setNextPath] = useState("/browse");
  const [callbackError, setCallbackError] = useState("");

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
      <h1 className="text-2xl font-bold text-ink">Sign in</h1>
      <p className="mt-1 mb-6 text-sm text-coffee">
        Sign in to negotiate prices and buy items.
      </p>

      {callbackError && (
        <p
          role="alert"
          className="mb-4 border border-bark bg-sand px-3 py-2 text-sm font-medium text-ink"
        >
          {callbackError}
        </p>
      )}

      <AuthForm mode="login" nextPath={nextPath} />
      <p className="mt-4 text-sm text-coffee">
        No account yet?{" "}
        <Link href="/register" className="font-semibold underline">
          Register
        </Link>
      </p>
    </div>
  );
}
