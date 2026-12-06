"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { CheckCircle, LogIn, Mail } from "lucide-react";

// Landing for GET /auth/callback?type=signup (also invite), which 302s to
// /confirm?status=confirmed once the session is established server-side.
export default function ConfirmPage() {
  const [confirmed, setConfirmed] = useState<boolean | null>(null);

  useEffect(() => {
    const status = new URLSearchParams(window.location.search).get("status");
    setConfirmed(status === "confirmed");
  }, []);

  return (
    <div className="mx-auto max-w-md py-12">
      <h1 className="flex items-center gap-2 text-2xl font-bold text-ink">
        {confirmed ? (
          <CheckCircle size={24} aria-hidden="true" />
        ) : (
          <Mail size={24} aria-hidden="true" />
        )}
        {confirmed ? "Email confirmed" : "Confirm your email"}
      </h1>

      {confirmed === true && (
        <>
          <p className="mt-2 text-sm text-coffee">
            Your account is ready. Sign in to start browsing and negotiating.
          </p>
          <Link
            href="/login"
            className="btn-primary mt-6 inline-flex items-center gap-2 px-5 py-2 font-semibold"
          >
            <LogIn size={16} aria-hidden="true" />
            Sign in
          </Link>
        </>
      )}

      {confirmed === false && (
        <p className="mt-2 text-sm text-coffee">
          Open the confirmation link from your email to activate the account.
        </p>
      )}
    </div>
  );
}
