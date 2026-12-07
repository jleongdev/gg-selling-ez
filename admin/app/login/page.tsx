"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Loader2, ShieldCheck } from "lucide-react";
import { useAdminAuth } from "@/lib/auth";
import { AdminLoginForm } from "@/components/auth/admin-login-form";
import { OtpForm } from "@/components/auth/otp-form";

type Step = { name: "credentials" } | { name: "otp"; handle: string; email: string };

function safeNext(value: string | null): string {
  // Accept only same-site paths; reject absolute and protocol-relative URLs.
  if (!value || !value.startsWith("/") || value.startsWith("//") || value.startsWith("/\\")) {
    return "/";
  }
  return value;
}

function Splash({ label }: { label: string }) {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center gap-3 bg-cream text-coffee">
      <Loader2 size={26} className="animate-spin" aria-hidden="true" />
      <p className="text-sm font-medium">{label}</p>
    </div>
  );
}

export default function LoginPage() {
  const router = useRouter();
  const { admin, loading } = useAdminAuth();
  const [step, setStep] = useState<Step>({ name: "credentials" });
  const [nextPath, setNextPath] = useState("/");
  const [ready, setReady] = useState(false);

  useEffect(() => {
    setNextPath(safeNext(new URLSearchParams(window.location.search).get("next")));
    setReady(true);
  }, []);

  // Already signed in: there is nothing to do here, so continue to `next`.
  useEffect(() => {
    if (loading || !admin || !ready) return;
    router.replace(nextPath);
  }, [admin, loading, nextPath, ready, router]);

  if (loading || (!loading && admin) || !ready) {
    return <Splash label={admin ? "Taking you to the console…" : "Loading…"} />;
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-cream px-4 py-10">
      <div className="w-full max-w-md">
        <div className="mb-6 flex items-center gap-3">
          <span className="flex h-11 w-11 items-center justify-center rounded-lg bg-ink text-cream">
            <ShieldCheck size={22} aria-hidden="true" />
          </span>
          <div>
            <p className="text-lg font-bold text-ink">gg-selling-ez</p>
            <p className="text-[0.7rem] font-semibold tracking-wide text-coffee uppercase">
              Admin Console
            </p>
          </div>
        </div>

        <div className="card p-6 shadow-sm">
          {step.name === "credentials" ? (
            <AdminLoginForm
              onOtpSent={(handle, email) => setStep({ name: "otp", handle, email })}
            />
          ) : (
            <OtpForm
              handle={step.handle}
              email={step.email}
              nextPath={nextPath}
              onBack={() => setStep({ name: "credentials" })}
            />
          )}
        </div>

        <p className="mt-4 text-center text-xs text-mocha">
          Authorised staff only. Every admin action is recorded in the audit log.
        </p>
      </div>
    </div>
  );
}
