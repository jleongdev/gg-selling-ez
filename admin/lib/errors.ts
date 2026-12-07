// Convert FastAPI error shapes into one readable message.
// `detail` can be a string, an object, or a list (validation errors).

export class ApiError extends Error {
  status: number;
  detail: unknown;
  retryAfterSeconds?: number;

  constructor(status: number, detail: unknown) {
    const message = detailToMessage(detail) ?? `Request failed (${status})`;
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
    if (
      detail &&
      typeof detail === "object" &&
      !Array.isArray(detail) &&
      typeof (detail as { retryAfterSeconds?: unknown }).retryAfterSeconds === "number"
    ) {
      this.retryAfterSeconds = (detail as { retryAfterSeconds: number }).retryAfterSeconds;
    }
  }
}

function detailToMessage(detail: unknown): string | null {
  if (detail == null) return null;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    // FastAPI validation errors: [{loc, msg, type}, ...]
    const parts = detail
      .map((item) => {
        if (item && typeof item === "object" && "msg" in item) {
          const msg = (item as { msg?: unknown }).msg;
          if (typeof msg === "string") return msg;
        }
        return null;
      })
      .filter((x): x is string => x !== null);
    return parts.length ? parts.join("; ") : null;
  }
  if (typeof detail === "object") {
    const obj = detail as Record<string, unknown>;
    if (typeof obj.message === "string") return obj.message;
    if (typeof obj.error === "string") return obj.error;
    if (typeof obj.errorText === "string") return obj.errorText;
    const known = ["code", "item_id", "user_id", "order_id", "status"];
    const parts = known
      .filter((k) => obj[k] !== undefined)
      .map((k) => `${k}: ${String(obj[k])}`);
    return parts.length ? parts.join("; ") : null;
  }
  return null;
}

/** A message safe to show in the UI for any thrown value. */
export function errorMessage(error: unknown, fallback: string): string {
  if (error instanceof ApiError) return error.message || fallback;
  if (error instanceof TypeError) return "The server is unreachable.";
  return fallback;
}
