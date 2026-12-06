"use client";

import { AlertTriangle, RefreshCw } from "lucide-react";

export default function Error({
  error: _error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <div className="flex flex-col items-start gap-4 py-16">
      <h1 className="flex items-center gap-2 text-2xl font-bold text-ink">
        <AlertTriangle size={24} aria-hidden="true" />
        Something went wrong
      </h1>
      <p className="text-sm text-coffee">
        An unexpected error occurred. Please try again.
      </p>
      <button
        type="button"
        onClick={reset}
        className="btn-primary inline-flex items-center gap-2 px-5 py-2 font-semibold"
      >
        <RefreshCw size={16} aria-hidden="true" />
        Try again
      </button>
    </div>
  );
}
