"use client";

import Link from "next/link";
import { AuthForm } from "@/components/auth/auth-form";

export default function LoginPage() {
  return (
    <div className="mx-auto max-w-md py-12">
      <h1 className="text-2xl font-bold text-ink">Sign in</h1>
      <p className="mt-1 mb-6 text-sm text-coffee">
        Sign in to negotiate prices and buy items.
      </p>
      <AuthForm mode="login" />
      <p className="mt-4 text-sm text-coffee">
        No account yet?{" "}
        <Link href="/register" className="font-semibold underline">
          Register
        </Link>
      </p>
    </div>
  );
}
