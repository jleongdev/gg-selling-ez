"use client";

export default function Error({
  error: _error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <div className="flex flex-col items-start gap-4 py-16">
      <h1 className="text-2xl font-bold text-ink">Something went wrong</h1>
      <p className="text-sm text-coffee">
        An unexpected error occurred. Please try again.
      </p>
      <button type="button" onClick={reset} className="btn-primary px-5 py-2 font-semibold">
        Try again
      </button>
    </div>
  );
}
