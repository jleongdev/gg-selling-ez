"use client";

import { useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import { AlertCircle, ArrowLeft, Loader2, ShieldCheck } from "lucide-react";
import { adminVerify2fa, useAdminAuth } from "@/lib/auth";
import { ApiError } from "@/lib/errors";

function otpError(error: unknown): string {
  if (error instanceof ApiError) {
    switch (error.status) {
      case 401:
        return "That code is invalid or has expired. Request a new code.";
      case 429:
        return "Too many attempts. Please wait a few minutes.";
      case 400:
        return "Enter the code exactly as it appears in the email.";
      default:
        return error.message || "Something went wrong. Please try again.";
    }
  }
  return "The server is unreachable. Please try again.";
}

export function OtpForm({
  handle,
  email,
  nextPath,
  onBack,
}: {
  handle: string;
  email: string;
  nextPath: string;
  onBack: () => void;
}) {
  const router = useRouter();
  const { refresh } = useAdminAuth();
  const [code, setCode] = useState("");
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setError("");

    const clean = code.replace(/\D/g, "");
    if (clean.length < 4) {
      setError("Enter the verification code from the email.");
      return;
    }

    setPending(true);
    try {
      await adminVerify2fa(handle, clean);
      const session = await refresh();
      if (!session) {
        setError("The code was accepted but the session could not be confirmed. Try signing in again.");
        return;
      }
      // Replace so the login page leaves the history stack.
      router.replace(nextPath);
    } catch (caught) {
      setError(otpError(caught));
    } finally {
      setPending(false);
    }
  }

  return (
    <form onSubmit={onSubmit} className="flex flex-col gap-4" noValidate>
      <div>
        <p className="text-[0.7rem] font-bold tracking-wide text-mocha uppercase">Step 2 of 2</p>
        <h2 className="mt-0.5 text-lg font-bold text-ink">Enter your verification code</h2>
        <p className="mt-1 text-sm text-coffee">
          We emailed a one-time code to <strong className="text-ink">{email}</strong>.
        </p>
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
          <ShieldCheck size={15} aria-hidden="true" />
          Verification code
        </span>
        <input
          className="input-base text-center font-mono text-xl tracking-[0.4em]"
          type="text"
          name="code"
          inputMode="numeric"
          autoComplete="one-time-code"
          autoFocus
          maxLength={8}
          value={code}
          placeholder="000000"
          onChange={(event) => setCode(event.target.value.replace(/\D/g, ""))}
        />
      </label>

      <button type="submit" className="btn-primary w-full py-2" disabled={pending}>
        {pending ? (
          <Loader2 size={16} className="animate-spin" aria-hidden="true" />
        ) : (
          <ShieldCheck size={16} aria-hidden="true" />
        )}
        {pending ? "Verifying…" : "Verify and open console"}
      </button>

      <button
        type="button"
        onClick={onBack}
        disabled={pending}
        className="btn-ghost inline-flex items-center justify-center gap-1.5 text-sm"
      >
        <ArrowLeft size={14} aria-hidden="true" />
        Use a different account
      </button>

      <p className="text-center text-xs text-mocha">
        Codes expire after a few minutes. In local development, read it in Mailpit at{" "}
        <span className="font-mono">http://localhost:8025</span>.
      </p>
    </form>
  );
}
