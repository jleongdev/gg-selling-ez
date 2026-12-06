"use client";

import { useState, type FormEvent } from "react";
import Link from "next/link";
import {
  AlertCircle,
  CheckCircle,
  KeyRound,
  Loader2,
  LogIn,
  Lock,
} from "lucide-react";
import { resetPassword } from "@/lib/auth";
import { ApiError } from "@/lib/errors";

// Reached only via GET /auth/callback?type=recovery, which opens a one-use
// recovery session cookie. Without that cookie the API answers 401/403.
export default function ResetPasswordPage() {
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);
  const [done, setDone] = useState(false);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setError("");

    if (password.length < 8) {
      setError("Password must be at least 8 characters.");
      return;
    }
    if (password !== confirm) {
      setError("Passwords do not match.");
      return;
    }

    setPending(true);
    try {
      await resetPassword(password);
      setDone(true);
    } catch (caught) {
      if (caught instanceof ApiError) {
        if (caught.status === 401 || caught.status === 403) {
          setError(
            "This reset link is invalid or has already been used. Request a new one.",
          );
        } else {
          setError(caught.message || "Could not update the password.");
        }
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
        Set a new password
      </h1>
      <p className="mt-1 mb-6 text-sm text-coffee">
        Choose a new password for your account.
      </p>

      {done ? (
        <div className="border border-tan bg-sand p-6">
          <h2 className="flex items-center gap-2 text-lg font-bold text-ink">
            <CheckCircle size={18} aria-hidden="true" />
            Password updated
          </h2>
          <p className="mt-2 text-sm text-coffee">
            Sign in with your new password. Other sessions have been signed out.
          </p>
          <Link
            href="/login"
            className="btn-primary mt-4 inline-flex items-center gap-2 px-5 py-2 font-semibold"
          >
            <LogIn size={16} aria-hidden="true" />
            Go to sign in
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
              <Lock size={15} aria-hidden="true" />
              New password
            </span>
            <input
              className="input-base"
              type="password"
              name="password"
              autoComplete="new-password"
              value={password}
              placeholder="At least 8 characters"
              onChange={(event) => setPassword(event.target.value)}
            />
          </label>

          <label>
            <span className="mb-1 flex items-center gap-1 text-sm font-semibold text-ink">
              <Lock size={15} aria-hidden="true" />
              Confirm password
            </span>
            <input
              className="input-base"
              type="password"
              name="confirm"
              autoComplete="new-password"
              value={confirm}
              placeholder="Repeat your new password"
              onChange={(event) => setConfirm(event.target.value)}
            />
          </label>

          <button
            type="submit"
            className="btn-primary inline-flex items-center justify-center gap-2 px-6 py-2 font-semibold"
            disabled={pending}
          >
            {pending ? (
              <Loader2 size={16} className="animate-spin" aria-hidden="true" />
            ) : (
              <CheckCircle size={16} aria-hidden="true" />
            )}
            {pending ? "Updating…" : "Update password"}
          </button>
        </form>
      )}

      <p className="mt-4 text-sm text-coffee">
        Need a new link?{" "}
        <Link
          href="/forgot-password"
          className="inline-flex items-center gap-1 font-semibold underline"
        >
          <KeyRound size={14} aria-hidden="true" />
          Request another
        </Link>
      </p>
    </div>
  );
}
