"use client";

import Image from "next/image";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { LogIn, LogOut, Store, UserCircle, UserPlus } from "lucide-react";
import { useAuth } from "@/lib/auth-context";
import { useToast } from "@/lib/toast";

export function SiteHeader() {
  const router = useRouter();
  const { user, loading, signOut } = useAuth();
  const toast = useToast();

  async function onSignOut() {
    try {
      await signOut();
      toast.add({
        id: "sign-out",
        title: "Signed out",
        description: "You have signed out of gg-selling-ez.",
        color: "success",
      });
    } catch {
      toast.add({
        id: "sign-out",
        title: "Signed out on this browser",
        description: "We couldn't reach the server. Sign in again to end other sessions.",
        color: "error",
      });
    }
    router.push("/");
  }

  return (
    <header className="border-b border-tan bg-sand">
      <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-3">
        <Link
          href="/"
          aria-label="gg-selling-ez home"
          className="inline-flex shrink-0 items-center rounded-md px-2 py-1 transition-colors hover:bg-tan"
        >
          <Image
            src="/gg-selling-ez.jpeg"
            alt="gg-selling-ez"
            width={1024}
            height={1024}
            priority
            className="h-10 w-auto"
          />
        </Link>
        <nav className="flex shrink-0 items-center gap-1 text-sm">
          <Link
            href="/browse"
            aria-label="Browse"
            className="inline-flex items-center gap-1.5 rounded-md px-2.5 py-1.5 font-semibold text-ink transition-colors hover:bg-tan sm:px-3"
          >
            <Store size={16} aria-hidden="true" />
            <span className="hidden sm:inline">Browse</span>
          </Link>

          {loading && <span className="text-coffee">…</span>}

          {!loading && !user && (
            <>
              <Link
                href="/login"
                aria-label="Sign in"
                className="inline-flex items-center gap-1.5 rounded-md px-2.5 py-1.5 font-semibold text-ink transition-colors hover:bg-tan sm:px-3"
              >
                <LogIn size={16} aria-hidden="true" />
                <span className="hidden sm:inline">Sign in</span>
              </Link>
              <Link
                href="/register"
                aria-label="Register"
                className="inline-flex items-center gap-1.5 rounded-md px-2.5 py-1.5 font-semibold text-ink transition-colors hover:bg-tan sm:px-3"
              >
                <UserPlus size={16} aria-hidden="true" />
                <span className="hidden sm:inline">Register</span>
              </Link>
            </>
          )}

          {!loading && user && (
            <>
              <Link
                href="/profile"
                aria-label="Your profile"
                title="Your profile"
                className="inline-flex max-w-[16rem] items-center gap-1.5 rounded-md px-2.5 py-1.5 font-semibold text-ink transition-colors hover:bg-tan sm:px-3"
              >
                <UserCircle size={16} aria-hidden="true" className="shrink-0" />
                <span className="hidden truncate sm:inline">
                  {typeof user.user_metadata?.display_name === "string" &&
                  user.user_metadata.display_name
                    ? user.user_metadata.display_name
                    : user.email}
                </span>
              </Link>
              <button
                type="button"
                onClick={onSignOut}
                aria-label="Sign out"
                className="btn-secondary inline-flex items-center gap-1.5 px-2.5 py-1 font-semibold sm:px-3"
              >
                <LogOut size={16} aria-hidden="true" />
                <span className="hidden sm:inline">Sign out</span>
              </button>
            </>
          )}
        </nav>
      </div>
    </header>
  );
}
