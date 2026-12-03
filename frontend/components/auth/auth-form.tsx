"use client";

import { useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { signIn, signUp } from "@/lib/auth";

type Mode = "login" | "register";

export function AuthForm({ mode }: { mode: Mode }) {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);
  const [registered, setRegistered] = useState(false);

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
        const result = await signIn(email, password);
        if (result.ok) {
          router.push("/browse");
          return;
        }
        setError("Sign in failed. Check your email and password.");
      } else {
        const result = await signUp(email, password);
        if (result.ok) {
          setRegistered(true);
          return;
        }
        setError("Registration failed. Please try again.");
      }
    } finally {
      setPending(false);
    }
  }

  if (registered) {
    return (
      <div className="border border-tan bg-sand p-6">
        <h2 className="text-lg font-bold text-ink">Account created</h2>
        <p className="mt-2 text-sm text-coffee">
          Check your email for a confirmation link, then sign in.
        </p>
        <Link
          href="/login"
          className="btn-primary mt-4 inline-block px-5 py-2 font-semibold"
        >
          Go to sign in
        </Link>
      </div>
    );
  }

  return (
    <form onSubmit={onSubmit} className="flex flex-col gap-4" noValidate>
      {error && (
        <p className="border border-bark bg-sand px-3 py-2 text-sm font-medium text-ink">
          {error}
        </p>
      )}

      <label>
        <span className="mb-1 block text-sm font-semibold text-ink">Email</span>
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
        <span className="mb-1 block text-sm font-semibold text-ink">Password</span>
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

      {mode === "register" && (
        <label>
          <span className="mb-1 block text-sm font-semibold text-ink">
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

      <button
        type="submit"
        className="btn-primary px-6 py-2 font-semibold"
        disabled={pending}
      >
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
