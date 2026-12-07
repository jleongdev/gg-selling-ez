// Convert FastAPI error shapes into one readable message.
// `detail` can be a string, an object (chat cooldown), or a list (validation).

export class ApiError extends Error {
  status: number;
  detail: unknown;
  retryAfterSeconds?: number;

  constructor(status: number, detail: unknown) {
    // i18n-ignore: English fallback; pages pass it through serverMessage().
    const message = detailToMessage(detail) ?? `Request failed (${status})`;
    super(message);
    this.name = "ApiError"; // i18n-ignore: class name, not text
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
    // Fallback: render "key: value" pairs for known hint fields.
    const known = ["code", "item_id", "user_id", "session_id", "status"];
    const parts = known
      .filter((k) => obj[k] !== undefined)
      .map((k) => `${k}: ${String(obj[k])}`);
    return parts.length ? parts.join("; ") : null;
  }
  return null;
}
