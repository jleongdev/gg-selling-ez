// Read and validate public env values.

export const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/$/, "");

export const TURNSTILE_SITE_KEY = process.env.NEXT_PUBLIC_TURNSTILE_SITE_KEY ?? "";

if (process.env.NODE_ENV === "production" && !process.env.NEXT_PUBLIC_API_URL) {
  // Fail fast: an unset API URL in production means every fetch hits a wrong origin.
  throw new Error("NEXT_PUBLIC_API_URL is not set");
}
