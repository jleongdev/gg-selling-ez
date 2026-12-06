"use client";

import { useCallback, useState, type FormEvent } from "react";
import Link from "next/link";
import {
  AlertCircle,
  KeyRound,
  Loader2,
  LogIn,
  Lock,
  Mail,
  MailCheck,
  UserPlus,
} from "lucide-react";
import { useRouter } from "next/navigation";
import { login, register } from "@/lib/auth";
import { useAuth } from "@/lib/auth-context";
import { ApiError } from "@/lib/errors";
import { Turnstile } from "./turnstile";

type Mode = "login" | "register";

// Map the backend's status codes onto wording a buyer can act on.
// (backend/domains/identity/auth_routes.py)
function authErrorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    switch (error.status) {
      case 401:
        return "Invalid email or password.";
      case 400:
        return error.message || "Could not complete that request.";
      case 403:
        return error.message || "This request was blocked. Please try again.";
      case 429:
        return error.message || "Too many attempts. Please wait a few minutes.";
      default:
        return error.message || "Something went wrong. Please try again.";
    }
  }
  return "The server is unreachable. Please try again.";
}

export function AuthForm({
  mode,
  nextPath = "/browse",
}: {
  mode: Mode;
  nextPath?: string;
}) {
  const router = useRouter();
  const { refresh } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [turnstileToken, setTurnstileToken] = useState("");
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);
  const [registered, setRegistered] = useState(false);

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
    if (password.length < 8) {
      setError("Password must be at least 8 characters.");
      return;
    }
    if (mode === "register" && password !== confirm) {
      setError("Passwords do not match.");
      return;
    }

    setPending(true);
    try {
      if (mode === "login") {
        await login(email.trim(), password, turnstileToken);
        await refresh(); // header and cache follow the new identity
        router.push(nextPath);
        return;
      }

      await register(email.trim(), password, turnstileToken);
      setRegistered(true);
    } catch (caught) {
      setError(authErrorMessage(caught));
    } finally {
      setPending(false);
    }
  }

  if (registered) {
    return (
      <div className="border border-tan bg-sand p-6">
        <h2 className="flex items-center gap-2 text-lg font-bold text-ink">
          <MailCheck size={18} aria-hidden="true" />
          Check your email
        </h2>
        <p className="mt-2 text-sm text-coffee">
          We sent a confirmation link to{" "}
          <strong className="text-ink">{email}</strong>. Open it, then sign in.
        </p>
        <Link
          href="/login"
          className="btn-primary mt-4 inline-flex items-center gap-2 px-5 py-2 font-semibold"
        >
          <LogIn size={16} aria-hidden="true" />
          Go to sign in
        </Link>
      </div>
    );
  }

  return (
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

      <label>
        <span className="mb-1 flex items-center gap-1 text-sm font-semibold text-ink">
          <Lock size={15} aria-hidden="true" />
          Password
        </span>
        <input
          className="input-base"
          type="password"
          name="password"
          autoComplete={mode === "login" ? "current-password" : "new-password"}
          value={password}
          placeholder="At least 8 characters"
          onChange={(event) => setPassword(event.target.value)}
        />
      </label>

      {mode === "login" && (
        <div className="text-sm">
          <Link
            href="/forgot-password"
            className="inline-flex items-center gap-1 font-medium text-coffee underline hover:text-ink"
          >
            <KeyRound size={14} aria-hidden="true" />
            Forgot your password?
          </Link>
        </div>
      )}

      {mode === "register" && (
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
            placeholder="Repeat your password"
            onChange={(event) => setConfirm(event.target.value)}
          />
        </label>
      )}

      <Turnstile onToken={onTurnstileToken} />

      <button
        type="submit"
        className="btn-primary inline-flex items-center justify-center gap-2 px-6 py-2 font-semibold"
        disabled={pending}
      >
        {pending ? (
          <Loader2 size={16} className="animate-spin" aria-hidden="true" />
        ) : mode === "login" ? (
          <LogIn size={16} aria-hidden="true" />
        ) : (
          <UserPlus size={16} aria-hidden="true" />
        )}
        {pending
          ? mode === "login"
            ? "Signing in…"
            : "Creating account…"
          : mode === "login"
            ? "Sign in"
            : "Create account"}
      </button>
    </form>
  );
}
