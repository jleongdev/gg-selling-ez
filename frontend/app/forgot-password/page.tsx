"use client";

import { useCallback, useState, type FormEvent } from "react";
import Link from "next/link";
import {
  AlertCircle,
  KeyRound,
  Loader2,
  LogIn,
  Mail,
  MailCheck,
  Send,
} from "lucide-react";
import { requestPasswordReset } from "@/lib/auth";
import { ApiError } from "@/lib/errors";
import { Turnstile } from "@/components/auth/turnstile";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [turnstileToken, setTurnstileToken] = useState("");
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);
  const [sent, setSent] = useState(false);

  const onTurnstileToken = useCallback((token: string) => {
    setTurnstileToken(token);
  }, []);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setError("");

    if (!email.trim().includes("@")) {
      setError("Enter a valid email address.");
      return;
    }

    setPending(true);
    try {
      await requestPasswordReset(email.trim(), turnstileToken);
      setSent(true);
    } catch (caught) {
      if (caught instanceof ApiError) {
        setError(caught.message || "Could not send the reset link.");
      } else {
        setError("The server is unreachable. Please try again.");
      }
    } finally {
      setPending(false);
    }
  }

  return (
    <div className="mx-auto max-w-md py-12">
      <h1 className="flex items-center gap-2 text-2xl font-bold text-ink">
        <KeyRound size={24} aria-hidden="true" />
        Forgot password
      </h1>
      <p className="mt-1 mb-6 text-sm text-coffee">
        Enter your email and we will send you a reset link.
      </p>

      {sent ? (
        <div className="border border-tan bg-sand p-6">
          <h2 className="flex items-center gap-2 text-lg font-bold text-ink">
            <MailCheck size={18} aria-hidden="true" />
            Check your email
          </h2>
          <p className="mt-2 text-sm text-coffee">
            If that address has an account, a reset link is on its way. The link
            can only be used once.
          </p>
          <Link
            href="/login"
            className="btn-primary mt-4 inline-flex items-center gap-2 px-5 py-2 font-semibold"
          >
            <LogIn size={16} aria-hidden="true" />
            Back to sign in
          </Link>
        </div>
      ) : (
        <form onSubmit={onSubmit} className="flex flex-col gap-4" noValidate>
          {error && (
            <p
              role="alert"
              className="flex items-center gap-2 border border-bark bg-sand px-3 py-2 text-sm font-medium text-ink"
            >
              <AlertCircle size={16} aria-hidden="true" className="shrink-0" />
              {error}
            </p>
          )}

          <label>
            <span className="mb-1 flex items-center gap-1 text-sm font-semibold text-ink">
              <Mail size={15} aria-hidden="true" />
              Email
            </span>
            <input
              className="input-base"
              type="email"
              name="email"
              autoComplete="email"
              value={email}
              placeholder="you@example.com"
              onChange={(event) => setEmail(event.target.value)}
            />
          </label>

          <Turnstile onToken={onTurnstileToken} />

          <button
            type="submit"
            className="btn-primary inline-flex items-center justify-center gap-2 px-6 py-2 font-semibold"
            disabled={pending}
          >
            {pending ? (
              <Loader2 size={16} className="animate-spin" aria-hidden="true" />
            ) : (
              <Send size={16} aria-hidden="true" />
            )}
            {pending ? "Sending…" : "Send reset link"}
          </button>
        </form>
      )}

      <p className="mt-4 text-sm text-coffee">
        Remembered it?{" "}
        <Link
          href="/login"
          className="inline-flex items-center gap-1 font-semibold underline"
        >
          <LogIn size={14} aria-hidden="true" />
          Sign in
        </Link>
      </p>
    </div>
  );
}
