"use client";

import Image from "next/image";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { LogIn, LogOut, Store, UserCircle, UserPlus } from "lucide-react";
import { useAuth } from "@/lib/auth-context";
import { useI18n } from "@/lib/i18n";
import { useToast } from "@/lib/toast";
import { LanguageToggle } from "./language-toggle";

export function SiteHeader() {
  const router = useRouter();
  const { user, loading, signOut } = useAuth();
  const toast = useToast();
  const { t } = useI18n();

  async function onSignOut() {
    try {
      await signOut();
      toast.add({
        id: "sign-out",
        title: t("toast.signedOut"),
        description: t("toast.signedOutBody"),
        color: "success",
      });
    } catch {
      toast.add({
        id: "sign-out",
        title: t("toast.signedOutLocal"),
        description: t("toast.signedOutLocalBody"),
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
          aria-label={t("nav.home")}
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
          <LanguageToggle />
          <Link
            href="/browse"
            aria-label={t("nav.browse")}
            className="inline-flex items-center gap-1.5 rounded-md px-2.5 py-1.5 font-semibold text-ink transition-colors hover:bg-tan sm:px-3"
          >
            <Store size={16} aria-hidden="true" />
            <span className="hidden sm:inline">{t("nav.browse")}</span>
          </Link>

          {loading && <span className="text-coffee">…</span>}

          {!loading && !user && (
            <>
              <Link
                href="/login"
                aria-label={t("nav.signIn")}
                className="inline-flex items-center gap-1.5 rounded-md px-2.5 py-1.5 font-semibold text-ink transition-colors hover:bg-tan sm:px-3"
              >
                <LogIn size={16} aria-hidden="true" />
                <span className="hidden sm:inline">{t("nav.signIn")}</span>
              </Link>
              <Link
                href="/register"
                aria-label={t("nav.register")}
                className="inline-flex items-center gap-1.5 rounded-md px-2.5 py-1.5 font-semibold text-ink transition-colors hover:bg-tan sm:px-3"
              >
                <UserPlus size={16} aria-hidden="true" />
                <span className="hidden sm:inline">{t("nav.register")}</span>
              </Link>
            </>
          )}

          {!loading && user && (
            <>
              <Link
                href="/profile"
                aria-label={t("nav.profile")}
                title={t("nav.profile")}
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
                aria-label={t("nav.signOut")}
                className="btn-secondary inline-flex items-center gap-1.5 px-2.5 py-1 font-semibold sm:px-3"
              >
                <LogOut size={16} aria-hidden="true" />
                <span className="hidden sm:inline">{t("nav.signOut")}</span>
              </button>
            </>
          )}
        </nav>
      </div>
    </header>
  );
}
