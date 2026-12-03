"use client";

import Link from "next/link";
import { AuthForm } from "@/components/auth/auth-form";

export default function RegisterPage() {
  return (
    <div className="mx-auto max-w-md py-12">
      <h1 className="text-2xl font-bold text-ink">Register</h1>
      <p className="mt-1 mb-6 text-sm text-coffee">
        Create a buyer account to chat with the AI and make purchases.
      </p>
      <AuthForm mode="register" />
      <p className="mt-4 text-sm text-coffee">
        Already have an account?{" "}
        <Link href="/login" className="font-semibold underline">
          Sign in
        </Link>
      </p>
    </div>
  );
}
