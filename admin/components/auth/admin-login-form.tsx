"use client";

import { useCallback, useState, type FormEvent } from "react";
import { AlertCircle, KeyRound, Loader2, Lock, Mail } from "lucide-react";
import { adminLogin } from "@/lib/auth";
import { errorMessage } from "@/lib/errors";
import { Turnstile } from "./turnstile";

export function AdminLoginForm({
  onOtpSent,
}: {
  onOtpSent: (handle: string, email: string) => void;
}) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [turnstileToken, setTurnstileToken] = useState("");
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);

  const onTurnstileToken = useCallback((token: string) => {
    setTurnstileToken(token);
  }, []);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setError("");

    const cleanEmail = email.trim();
    if (!cleanEmail.includes("@")) {
      setError("Enter a valid email address.");
      return;
    }
    if (!password) {
      setError("Enter your password.");
      return;
    }

    setPending(true);
    try {
      const result = await adminLogin(cleanEmail, password, turnstileToken);
      onOtpSent(result.handle, cleanEmail);
    } catch (caught) {
      setError(errorMessage(caught, "The server is unreachable. Please try again."));
    } finally {
      setPending(false);
    }
  }

  return (
    <form onSubmit={onSubmit} className="flex flex-col gap-4" noValidate>
      <div>
        <p className="text-[0.7rem] font-bold tracking-wide text-mocha uppercase">Step 1 of 2</p>
        <h2 className="mt-0.5 text-lg font-bold text-ink">Sign in</h2>
        <p className="mt-1 text-sm text-coffee">Use your admin email and password.</p>
      </div>

      {error && (
        <p
          role="alert"
          className="flex items-center gap-2 rounded-md border border-bark bg-sand px-3 py-2 text-sm font-medium text-ink"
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
          autoComplete="username"
          value={email}
          placeholder="admin@example.com"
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
          autoComplete="current-password"
          value={password}
          placeholder="Your password"
          onChange={(event) => setPassword(event.target.value)}
        />
      </label>

      <Turnstile onToken={onTurnstileToken} />

      <button
        type="submit"
        className="btn-primary w-full py-2"
        disabled={pending}
      >
        {pending ? (
          <Loader2 size={16} className="animate-spin" aria-hidden="true" />
        ) : (
          <KeyRound size={16} aria-hidden="true" />
        )}
        {pending ? "Sending verification code…" : "Continue"}
      </button>

      <p className="text-center text-xs text-mocha">
        In local development, the verification code appears in Mailpit at{" "}
        <span className="font-mono">http://localhost:8025</span>.
      </p>
    </form>
  );
}
