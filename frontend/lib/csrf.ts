// Read the readable buyer CSRF cookie set by FastAPI (nl_csrf).

const CSRF_COOKIE_NAME = "nl_csrf";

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
