"use client";

import { useEffect } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { LogIn, UserPlus } from "lucide-react";
import { AuthForm } from "@/components/auth/auth-form";
import { useAuth } from "@/lib/auth-context";
import { useI18n } from "@/lib/i18n";

export default function RegisterPage() {
  const router = useRouter();
  const { user, loading } = useAuth();
  const { t } = useI18n();

  // Already signed in: registering again makes no sense, so go shopping.
  useEffect(() => {
    if (!loading && user) router.replace("/browse");
  }, [loading, user, router]);

  return (
    <div className="mx-auto max-w-md py-12">
      <h1 className="flex items-center gap-2 text-2xl font-bold text-ink">
        <UserPlus size={24} aria-hidden="true" />
        {t("nav.register")}
      </h1>
      <p className="mt-1 mb-6 text-sm text-coffee">{t("register.lead")}</p>
      <AuthForm mode="register" />
      <p className="mt-4 text-sm text-coffee">
        {t("register.haveAccount")}{" "}
        <Link
          href="/login"
          className="inline-flex items-center gap-1 font-semibold underline"
        >
          <LogIn size={14} aria-hidden="true" />
          {t("nav.signIn")}
        </Link>
      </p>
    </div>
  );
}
