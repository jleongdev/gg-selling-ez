"use client";

import Link from "next/link";
import { LogIn, UserPlus } from "lucide-react";
import { AuthForm } from "@/components/auth/auth-form";

export default function RegisterPage() {
  return (
    <div className="mx-auto max-w-md py-12">
      <h1 className="flex items-center gap-2 text-2xl font-bold text-ink">
        <UserPlus size={24} aria-hidden="true" />
        Register
      </h1>
      <p className="mt-1 mb-6 text-sm text-coffee">
        Create a buyer account to negotiate with a sales agent and make purchases.
      </p>
      <AuthForm mode="register" />
      <p className="mt-4 text-sm text-coffee">
        Already have an account?{" "}
        <Link
          href="/login"
          className="inline-flex items-center gap-1 font-semibold underline"
        >
          <LogIn size={14} aria-hidden="true" />
          Sign in
        </Link>
      </p>
    </div>
  );
}
