"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth-context";

export function SiteHeader() {
  const router = useRouter();
  const { user, loading, signOut } = useAuth();

  async function onSignOut() {
    await signOut();
    router.push("/");
  }

  return (
    <header className="border-b border-tan bg-sand">
      <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-3">
        <Link
          href="/"
          className="rounded-md px-2 py-1 text-xl font-bold text-ink transition-colors hover:bg-tan"
        >
          gg-selling-ez
        </Link>
        <nav className="flex items-center gap-1 text-sm">
          <Link
            href="/browse"
            className="rounded-md px-3 py-1.5 font-semibold text-ink transition-colors hover:bg-tan"
          >
            Browse
          </Link>

          {loading && <span className="text-coffee">…</span>}

          {!loading && !user && (
            <>
              <Link
                href="/login"
                className="rounded-md px-3 py-1.5 font-semibold text-ink transition-colors hover:bg-tan"
              >
                Sign in
              </Link>
              <Link
                href="/register"
                className="rounded-md px-3 py-1.5 font-semibold text-ink transition-colors hover:bg-tan"
              >
                Register
              </Link>
            </>
          )}

          {!loading && user && (
            <>
              <span className="hidden max-w-[16rem] truncate text-coffee sm:inline">
                {user.email}
              </span>
              <button
                type="button"
                onClick={onSignOut}
                className="btn-secondary px-3 py-1 font-semibold"
              >
                Sign out
              </button>
            </>
          )}
        </nav>
      </div>
    </header>
  );
}
