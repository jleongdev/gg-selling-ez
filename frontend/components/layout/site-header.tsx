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
        <Link href="/" className="text-xl font-bold text-ink">
          gg-selling-ez
        </Link>
        <nav className="flex items-center gap-4 text-sm">
          <Link href="/browse" className="font-semibold text-ink hover:underline">
            Browse
          </Link>

          {loading && <span className="text-coffee">…</span>}

          {!loading && !user && (
            <>
              <Link href="/login" className="font-semibold text-ink hover:underline">
                Sign in
              </Link>
              <Link href="/register" className="font-semibold text-ink hover:underline">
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
