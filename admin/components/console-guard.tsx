"use client";

import { useEffect } from "react";
import { usePathname, useRouter } from "next/navigation";
import { Loader2 } from "lucide-react";
import { useAdminAuth } from "@/lib/auth";
import { AdminShell } from "./admin-shell";

function Splash({ label }: { label: string }) {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center gap-3 bg-cream text-coffee">
      <Loader2 size={26} className="animate-spin" aria-hidden="true" />
      <p className="text-sm font-medium">{label}</p>
    </div>
  );
}

function safeNext(pathname: string | null): string {
  if (!pathname || !pathname.startsWith("/") || pathname.startsWith("//") || pathname.startsWith("/\\")) {
    return "/";
  }
  return pathname;
}

export function ConsoleGuard({ children }: { children: React.ReactNode }) {
  const { admin, loading } = useAdminAuth();
  const router = useRouter();
  const pathname = usePathname();

  useEffect(() => {
    if (loading || admin) return;
    router.replace(`/login?next=${encodeURIComponent(safeNext(pathname))}`);
  }, [admin, loading, pathname, router]);

  if (loading) return <Splash label="Checking your session…" />;
  if (!admin) return <Splash label="Redirecting to sign in…" />;

  return <AdminShell>{children}</AdminShell>;
}
