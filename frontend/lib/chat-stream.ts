// Client for POST /chat/stream.
//
// The backend speaks the AI SDK v1 UI message stream (header
// `x-vercel-ai-ui-message-stream: v1`): `data: {json}` frames separated by a
// blank line, terminated by `data: [DONE]`. We parse it by hand rather than
// pull in `ai` + `@ai-sdk/react`, so the protocol match is explicit and no
// package upgrade can silently break it. Frames come from
// backend/domains/negotiation/routes.py (_run_turn).

import { API_URL } from "./env";
import { readCsrfToken } from "./csrf";
import { ApiError } from "./errors";

export interface ChatStreamHandlers {
  onTextDelta: (delta: string) => void;
  onStatus?: (status: string) => void;
  onDiscount?: (discountedPrice: number) => void;
  onProvider?: (provider: string) => void;
  onCooldownWarning?: (remaining: number) => void;
  onTurnTimeout?: (partial: boolean) => void;
  onError?: (message: string) => void;
  onFinish?: () => void;
}

interface StreamBody {
  userId: string;
  message: string;
  itemId?: string;
  language?: string;
}

const STATUS_PATTERN = /\[\[STATUS:([^\]]*)\]\]/g;

// A status token is emitted as its own delta, but strip defensively from any
// delta so it can never reach the transcript.
function splitStatus(delta: string): { text: string; statuses: string[] } {
  const statuses: string[] = [];
  const text = delta.replace(STATUS_PATTERN, (_match, status: string) => {
    statuses.push(status);
    return "";
  });
  return { text, statuses };
}

export async function streamChat(
  body: StreamBody,
  handlers: ChatStreamHandlers,
  signal?: AbortSignal,
): Promise<void> {
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  const csrf = readCsrfToken();
  if (csrf) headers["X-CSRF-Token"] = csrf;

  const response = await fetch(`${API_URL}/chat/stream`, {
    method: "POST",
    headers,
    credentials: "include",
    body: JSON.stringify({
      user_id: body.userId,
      message: body.message,
      ...(body.itemId ? { item_id: body.itemId } : {}),
      ...(body.language ? { language: body.language } : {}),
    }),
    signal,
  });

  if (!response.ok) {
    let detail: unknown = null;
    try {
      const text = await response.text();
      if (text) detail = JSON.parse(text)?.detail ?? null;
    } catch {
      // Non-JSON body; status alone is enough.
    }
    throw new ApiError(response.status, detail);
  }

  const reader = response.body?.getReader();
  if (!reader) {
    throw new ApiError(502, "The chat stream returned no body."); // i18n-ignore: shown via serverMessage, translated outside English
  }

  const decoder = new TextDecoder();
  let buffer = "";

  try {
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });

      let boundary = buffer.indexOf("\n\n");
      while (boundary !== -1) {
        const rawFrame = buffer.slice(0, boundary);
        buffer = buffer.slice(boundary + 2);
        boundary = buffer.indexOf("\n\n");

        // Frames are one or more `data:` lines; anything else is a comment.
        const dataLines = rawFrame
          .split("\n")
          .filter((line) => line.startsWith("data:"))
          .map((line) => line.slice(5).trimStart());
        if (dataLines.length === 0) continue;

        const payload = dataLines.join("\n");
        if (payload === "[DONE]") {
          handlers.onFinish?.();
          return;
        }

        handleFrame(payload, handlers);
      }
    }
  } finally {
    reader.releaseLock();
  }

  handlers.onFinish?.();
}

function handleFrame(payload: string, handlers: ChatStreamHandlers): void {
  let frame: Record<string, unknown>;
  try {
    frame = JSON.parse(payload) as Record<string, unknown>;
  } catch {
    return; // Ignore anything that is not JSON.
  }

  const type = frame.type;
  switch (type) {
    case "text-delta": {
      const delta = typeof frame.delta === "string" ? frame.delta : "";
      const { text, statuses } = splitStatus(delta);
      for (const status of statuses) handlers.onStatus?.(status);
      if (text) handlers.onTextDelta(text);
      break;
    }
    case "data-discount": {
      const data = frame.data as { discounted_price?: unknown } | undefined;
      if (typeof data?.discounted_price === "number") {
        handlers.onDiscount?.(data.discounted_price);
      }
      break;
    }
    case "data-provider": {
      const data = frame.data;
      if (typeof data === "string") handlers.onProvider?.(data);
      break;
    }
    case "data-cooldown-warning": {
      const data = frame.data as { remaining?: unknown } | undefined;
      if (typeof data?.remaining === "number") {
        handlers.onCooldownWarning?.(data.remaining);
      }
      break;
    }
    case "data-turn-timeout": {
      const data = frame.data as { partial?: unknown } | undefined;
      handlers.onTurnTimeout?.(Boolean(data?.partial));
      break;
    }
    case "error": {
      const message =
        typeof frame.errorText === "string"
          ? frame.errorText
          : "Something went wrong. Please try again."; // i18n-ignore: shown via serverMessage, translated outside English
      handlers.onError?.(message);
      break;
    }
    // start / text-start / text-end / finish carry no client action.
    default:
      break;
  }
}
