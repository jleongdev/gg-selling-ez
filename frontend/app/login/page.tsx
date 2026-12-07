"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth-context";
import { AlertCircle, LogIn, UserPlus } from "lucide-react";
import { AuthForm } from "@/components/auth/auth-form";
import { useI18n, type MessageKey } from "@/lib/i18n";

// GET /auth/callback 302s here with ?error=... on a failed email link or OAuth.
const CALLBACK_ERRORS: Record<string, MessageKey> = {
  link_invalid: "login.linkInvalid",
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
  const { t } = useI18n();
  const [nextPath, setNextPath] = useState("/browse");
  const [callbackError, setCallbackError] = useState<{ key?: MessageKey; raw?: string } | null>(null);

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
      const key = CALLBACK_ERRORS[error];
      setCallbackError(key ? { key } : { raw: decodeURIComponent(error) });
    }
  }, []);

  return (
    <div className="mx-auto max-w-md py-12">
      <h1 className="flex items-center gap-2 text-2xl font-bold text-ink">
        <LogIn size={24} aria-hidden="true" />
        {t("nav.signIn")}
      </h1>
      <p className="mt-1 mb-6 text-sm text-coffee">{t("login.lead")}</p>

      {callbackError && (
        <p
          role="alert"
          className="mb-4 flex items-center gap-2 border border-bark bg-sand px-3 py-2 text-sm font-medium text-ink"
        >
          <AlertCircle size={16} aria-hidden="true" className="shrink-0" />
          {callbackError.key ? t(callbackError.key) : callbackError.raw}
        </p>
      )}

      <AuthForm mode="login" nextPath={nextPath} />
      <p className="mt-4 text-sm text-coffee">
        {t("login.noAccount")}{" "}
        <Link
          href="/register"
          className="inline-flex items-center gap-1 font-semibold underline"
        >
          <UserPlus size={14} aria-hidden="true" />
          {t("nav.register")}
        </Link>
      </p>
    </div>
  );
}
