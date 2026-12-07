"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { CheckCircle, LogIn, Mail } from "lucide-react";
import { useAuth } from "@/lib/auth-context";

type Phase = "loading" | "signed-in" | "confirmed" | "pending";

const COUNTDOWN_SECONDS = 3;

// Landing for GET /auth/callback after a sign-up link.
// - ?status=confirmed&signed_in=1: the link was opened in the browser that
//   registered, so the session is open. Count down, then onboard.
// - ?status=confirmed: confirmed from another browser. Ask them to sign in.
export default function ConfirmPage() {
  const router = useRouter();
  const { refresh } = useAuth();
  const [phase, setPhase] = useState<Phase>("loading");
  const [seconds, setSeconds] = useState(COUNTDOWN_SECONDS);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    if (params.get("status") !== "confirmed") {
      setPhase("pending");
      return;
    }
    if (params.get("signed_in") !== "1") {
      setPhase("confirmed");
      return;
    }
    // The cookie was set on the redirect; make the header pick it up.
    refresh()
      .then((user) => setPhase(user ? "signed-in" : "confirmed"))
      .catch(() => setPhase("confirmed"));
  }, [refresh]);

  useEffect(() => {
    if (phase !== "signed-in") return;
    if (seconds <= 0) {
      router.replace("/onboarding");
      return;
    }
    const timer = window.setTimeout(() => setSeconds((s) => s - 1), 1000);
    return () => window.clearTimeout(timer);
  }, [phase, seconds, router]);

  if (phase === "loading") return null;

  return (
    <div className="mx-auto max-w-md py-12">
      <h1 className="flex items-center gap-2 text-2xl font-bold text-ink">
        {phase === "pending" ? (
          <Mail size={24} aria-hidden="true" />
        ) : (
          <CheckCircle size={24} aria-hidden="true" />
        )}
        {phase === "pending" ? "Confirm your email" : "Your email has been confirmed"}
      </h1>

      {phase === "signed-in" && (
        <>
          <p className="mt-2 text-sm text-coffee" aria-live="polite">
            You are signed in. Redirecting in{" "}
            <span className="font-semibold tabular-nums text-ink">{Math.max(seconds, 1)}</span>…
          </p>
          <Link
            href="/onboarding"
            className="btn-primary mt-6 inline-flex items-center gap-2 px-5 py-2 font-semibold"
          >
            Continue now
          </Link>
        </>
      )}

      {phase === "confirmed" && (
        <>
          <p className="mt-2 text-sm text-coffee">
            Please sign in to continue.
          </p>
          <Link
            href="/login?next=%2Fonboarding"
            className="btn-primary mt-6 inline-flex items-center gap-2 px-5 py-2 font-semibold"
          >
            <LogIn size={16} aria-hidden="true" />
            Sign in
          </Link>
        </>
      )}

      {phase === "pending" && (
        <p className="mt-2 text-sm text-coffee">
          Open the confirmation link from your email to activate the account.
        </p>
      )}
    </div>
  );
}
