// Read the readable admin CSRF cookie set by FastAPI (csrf_token).
// The buyer app uses nl_csrf; the two must never be mixed.

export const CSRF_COOKIE_NAME = "csrf_token";

export function readCsrfToken(): string {
  if (typeof document === "undefined") return "";
  const match = document.cookie
    .split("; ")
    .find((row) => row.startsWith(`${CSRF_COOKIE_NAME}=`));
  if (!match) return "";
  try {
    return decodeURIComponent(match.slice(CSRF_COOKIE_NAME.length + 1));
  } catch {
    return "";
  }
}
