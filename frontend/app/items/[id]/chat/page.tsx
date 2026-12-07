"use client";

import { use, useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import Link from "next/link";
import { useQueryClient } from "@tanstack/react-query";
import {
  AlertCircle,
  ArrowLeft,
  Bot,
  CreditCard,
  History,
  Loader2,
  Send,
  Tag,
  User,
} from "lucide-react";
import { MessageContent } from "@/components/chat/message-content";
import { useBuyNow } from "@/hooks/use-buy-now";
import { useItem } from "@/hooks/use-item";
import { useAuth } from "@/lib/auth-context";
import {
  getChatHistory,
  getChatSettings,
  getMyOrders,
  markRead,
  sendTyping,
  type ChatMessage,
} from "@/lib/chat";
import { streamChat } from "@/lib/chat-stream";
import { API_URL } from "@/lib/env";
import { ApiError } from "@/lib/errors";
import { formatMYR } from "@/lib/format";
import { INTL_LOCALE, serverMessage, useI18n, type MessageKey } from "@/lib/i18n";
import { effectivePrice, isSold, localizedItem, parseImages, savingsForPrice } from "@/lib/items";
import { queryKeys } from "@/lib/query-keys";
import type { Item } from "@/lib/types";

interface Message {
  id: string;
  role: "user" | "assistant" | "system";
  content: string;
}

let messageSeq = 0;
// The backend's tool status phrases (negotiation/bot.py TOOL_STATUS_TEXT).
const STATUS_KEYS: Record<string, MessageKey> = {
  "Understanding the item...": "status.item",
  "Generating payment link...": "status.paymentLink",
  "Cancelling your payment link...": "status.cancelLink",
  "Saving your shipping details...": "status.saveShipping",
  "Checking your saved details...": "status.savedDetails",
  "Checking your orders...": "status.orders",
  "Evaluating your offer...": "status.offer",
  "Searching the market...": "status.market",
  "Checking discounts...": "status.discounts",
  "Connecting to human seller...": "status.human",
};

function nextId(): string {
  messageSeq += 1;
  return `m${messageSeq}`;
}

// History rows are {role, content, source}; the console writes seller replies
// as role "ai" + source "admin", so both render as the assistant.
function toMessage(row: ChatMessage): Message {
  const role =
    row.role === "human" ? "user" : row.role === "system" ? "system" : "assistant";
  return { id: nextId(), role, content: row.content };
}

interface SSEEvent {
  type?: string;
  message?: string;
  role?: string;
  source?: string;
  notify?: boolean;
}

const HISTORY_PAGE = 20;
const TYPING_THROTTLE_MS = 3000;

export default function ChatPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = use(params);
  const itemId = decodeURIComponent(id ?? "");
  const { data: item, isPending: itemPending, isError: itemError, error: itemErrorObj } =
    useItem(itemId, true);
  const { user, loading: authLoading } = useAuth();
  const { locale, t } = useI18n();
  const queryClient = useQueryClient();

  const [messages, setMessages] = useState<Message[]>([]);
  const [hasMore, setHasMore] = useState(false);
  const [nextOffset, setNextOffset] = useState(0);
  const [loadingOlder, setLoadingOlder] = useState(false);
  const [draft, setDraft] = useState("");
  const [sending, setSending] = useState(false);
  const [statusLabel, setStatusLabel] = useState("");
  const [errorText, setErrorText] = useState("");
  const [cooldown, setCooldown] = useState(0);
  const [aiEnabled, setAiEnabled] = useState(true);
  const [sellerTyping, setSellerTyping] = useState(false);
  // The buyer of a sold item keeps the chat: the agent still needs their
  // delivery confirmation after payment. Everyone else sees it closed.
  const [purchased, setPurchased] = useState(false);
  const [orderStatus, setOrderStatus] = useState<string | null>(null);

  const scrollRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const streamAbort = useRef<AbortController | null>(null);
  const historyLoaded = useRef(false);
  const renderedContents = useRef<Set<string>>(new Set());
  // The backend also broadcasts the finished reply on the notification stream,
  // just before it closes the chat stream. Track the live text so that frame is
  // recognised as already on screen instead of appending a second bubble.
  const streamingReplyActive = useRef(false);
  const streamingReplyText = useRef("");
  const lastTypingPing = useRef(0);
  const typingTimer = useRef<number | null>(null);

  const userId = user?.id ?? null;
  const itemUuid = item?.item_id ?? item?.id ?? itemId;
  const { buyNow, pending: checkoutPending, error: checkoutError } = useBuyNow(
    itemUuid, item ? effectivePrice(item) : undefined, itemId,
  );

  const remember = useCallback((content: string) => {
    if (content) renderedContents.current.add(content);
  }, []);

  // --- History -------------------------------------------------------------
  useEffect(() => {
    if (!userId || !item || historyLoaded.current) return;
    historyLoaded.current = true;
    let cancelled = false;

    getChatHistory(userId, HISTORY_PAGE, 0)
      .then((page) => {
        if (cancelled) return;
        const mapped = page.messages.map(toMessage);
        mapped.forEach((m) => remember(m.content));
        setMessages(mapped);
        setHasMore(page.has_more);
        setNextOffset(page.next_offset);
        void markRead(userId).catch(() => undefined);
      })
      .catch(() => {
        if (!cancelled) historyLoaded.current = false;
      });

    getChatSettings(userId)
      .then((settings) => {
        if (!cancelled) setAiEnabled(settings.ai_enabled);
      })
      .catch(() => undefined);

    return () => {
      cancelled = true;
    };
  }, [userId, item, remember]);

  // --- Did this buyer purchase the item? -----------------------------------
  const itemSold = item ? isSold(item) : false;
  useEffect(() => {
    if (!userId || !itemSold) return;
    let cancelled = false;
    getMyOrders(userId)
      .then(({ orders }) => {
        if (cancelled) return;
        const mine = orders.find((order) => order.item_id === itemUuid);
        setPurchased(Boolean(mine));
        setOrderStatus(mine?.status ?? null);
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, [userId, itemSold, itemUuid]);

  // --- Live notifications (new messages, typing) ---------------------------
  useEffect(() => {
    if (!userId) return;

    const source = new EventSource(`${API_URL}/chat/notifications/stream`, {
      withCredentials: true,
    });

    source.addEventListener("message", (event) => {
      let payload: SSEEvent;
      try {
        payload = JSON.parse((event as MessageEvent).data) as SSEEvent;
      } catch {
        return;
      }

      if (payload.type === "typing") {
        // The buyer's own ping echoes back with role "customer"; ignore it.
        if (payload.role && payload.role !== "customer") {
          setSellerTyping(true);
          if (typingTimer.current) window.clearTimeout(typingTimer.current);
          typingTimer.current = window.setTimeout(
            () => setSellerTyping(false),
            4000,
          );
        }
        return;
      }

      if (payload.type !== "new_message" || !payload.message) return;
      // Our own message echoes with source "human"; the reply we streamed is
      // delivered again on this channel — both are already on screen.
      if (payload.source === "human") return;
      if (renderedContents.current.has(payload.message)) return;

      // The backend broadcasts the finished AI reply here before it closes the
      // chat stream, so the same text is still arriving as text-deltas. Claim
      // it as rendered instead of adding a second copy.
      const text = payload.message;
      const live = streamingReplyText.current.trim();
      if (
        payload.source === "ai" &&
        streamingReplyActive.current &&
        live &&
        (text.trim() === live || text.trim().startsWith(live))
      ) {
        remember(text);
        return;
      }

      remember(payload.message);
      setMessages((current) => [
        ...current,
        {
          id: nextId(),
          role: payload.role === "system" ? "system" : "assistant",
          content: payload.message as string,
        },
      ]);
      void markRead(userId).catch(() => undefined);
    });

    return () => {
      source.close();
      if (typingTimer.current) window.clearTimeout(typingTimer.current);
    };
  }, [userId, remember]);

  // --- Cooldown countdown --------------------------------------------------
  const cooling = cooldown > 0;
  useEffect(() => {
    if (!cooling) return;
    const timer = setInterval(() => {
      setCooldown((seconds) => (seconds > 0 ? seconds - 1 : 0));
    }, 1000);
    return () => clearInterval(timer);
  }, [cooling]);

  // --- Scroll to bottom on new content ------------------------------------
  useEffect(() => {
    const node = scrollRef.current;
    if (node) node.scrollTop = node.scrollHeight;
  }, [messages, statusLabel, sellerTyping]);

  // --- Restore focus after a send ----------------------------------------
  // The input is disabled while sending, which drops focus.
  const wasSending = useRef(false);
  useEffect(() => {
    if (wasSending.current && !sending) inputRef.current?.focus();
    wasSending.current = sending;
  }, [sending]);

  // Abort the current stream when the chat's buyer or item changes.
  useEffect(() => {
    return () => {
      streamAbort.current?.abort();
    };
  }, [userId, itemUuid]);

  const onDraftChange = useCallback(
    (value: string) => {
      setDraft(value);
      if (!userId) return;
      const now = Date.now();
      if (now - lastTypingPing.current < TYPING_THROTTLE_MS) return;
      lastTypingPing.current = now;
      void sendTyping(userId).catch(() => undefined);
    },
    [userId],
  );

  async function onSend(event?: FormEvent) {
    event?.preventDefault();
    const text = draft.trim();
    if (!text || !userId || !item || sending || cooldown > 0) return;

    setDraft("");
    setErrorText("");
    setStatusLabel("");

    const assistantId = nextId();
    setMessages((current) => [
      ...current,
      { id: nextId(), role: "user", content: text },
      { id: assistantId, role: "assistant", content: "" },
    ]);
    setSending(true);
    streamingReplyActive.current = true;
    streamingReplyText.current = "";

    const controller = new AbortController();
    streamAbort.current = controller;
    let collected = "";

    try {
      await streamChat(
        { userId, message: text, itemId: itemUuid },
        {
          onTextDelta: (delta) => {
            collected += delta;
            streamingReplyText.current = collected;
            if (delta.trim()) setStatusLabel("");
            setMessages((current) =>
              current.map((message) =>
                message.id === assistantId
                  ? { ...message, content: message.content + delta }
                  : message,
              ),
            );
          },
          onStatus: (status) => setStatusLabel(status),
          onDiscount: (price) => {
            if (controller.signal.aborted) return;
            const queryKey = queryKeys.item(itemId, userId);
            // The structured discount frame is emitted after the server saves the quote.
            queryClient.setQueryData<Item>(queryKey, (current) =>
              current && price > 0 && price < current.price ? { ...current, discounted_price: price } : current,
            );
            void queryClient.invalidateQueries({ queryKey });
          },
          onError: (message) => setErrorText(serverMessage(locale, message, t("chat.errGeneric"))),
          onTurnTimeout: () =>
            setErrorText(t("chat.errTimeout")),
        },
        controller.signal,
      );
    } catch (caught) {
      if (caught instanceof ApiError) {
        if (caught.status === 401) {
          setErrorText(t("chat.errSession"));
        } else if (caught.status === 429) {
          setCooldown(caught.retryAfterSeconds ?? 30);
          setErrorText(
            caught.retryAfterSeconds
              ? t("chat.errRateSeconds", { seconds: caught.retryAfterSeconds })
              : t("chat.errRate"),
          );
        } else {
          setErrorText(serverMessage(locale, caught.message, t("chat.errGeneric")));
        }
      } else if ((caught as Error)?.name !== "AbortError") {
        setErrorText(t("chat.errServer"));
      }
    } finally {
      streamingReplyActive.current = false;
      streamingReplyText.current = "";
      if (collected) remember(collected);
      if (!collected) {
        // No text arrived (error, cooldown, or AI paused): drop the empty bubble.
        setMessages((current) =>
          current.filter((message) => message.id !== assistantId),
        );
      }
      setSending(false);
      setStatusLabel("");
      streamAbort.current = null;
      void markRead(userId).catch(() => undefined);
    }
  }

  async function onLoadOlder() {
    if (!userId || loadingOlder) return;
    setLoadingOlder(true);
    try {
      const page = await getChatHistory(userId, HISTORY_PAGE, nextOffset);
      const mapped = page.messages.map(toMessage);
      mapped.forEach((m) => remember(m.content));
      setMessages((current) => [...mapped, ...current]);
      setHasMore(page.has_more);
      setNextOffset(page.next_offset);
    } catch {
      setErrorText(t("chat.errOlder"));
    } finally {
      setLoadingOlder(false);
    }
  }

  // --- Guards --------------------------------------------------------------
  if (itemPending || authLoading) {
    return (
      <p className="flex items-center gap-2 text-ink">
        <Loader2 size={18} className="animate-spin" aria-hidden="true" />
        {t("chat.loading")}
      </p>
    );
  }

  if (itemError || !item) {
    return (
      <div className="flex flex-col gap-3">
        <p className="flex items-center gap-2 text-ink">
          <AlertCircle size={18} aria-hidden="true" />
          {itemErrorObj instanceof ApiError
            ? serverMessage(locale, itemErrorObj.message, t("chat.loadError"))
            : t("chat.loadError")}
        </p>
        <Link
          href="/browse"
          className="inline-flex items-center gap-1 text-sm font-medium text-coffee underline"
        >
          <ArrowLeft size={15} aria-hidden="true" />
          {t("item.back")}
        </Link>
      </div>
    );
  }

  if (!user) {
    const next = `/items/${itemId}/chat`;
    return (
      <div className="mx-auto max-w-md py-12">
        <Link
          href={`/items/${itemId}`}
          className="mb-6 inline-flex items-center gap-1 text-sm font-medium text-coffee underline hover:text-ink"
        >
          <ArrowLeft size={15} aria-hidden="true" />
          {t("chat.backToItem")}
        </Link>
        <h1 className="text-2xl font-bold text-ink">{t("chat.signInTitle")}</h1>
        <p className="mt-2 text-sm text-coffee">{t("chat.signInBody")}</p>
        <div className="mt-6 flex gap-3">
          <Link
            href={`/login?next=${encodeURIComponent(next)}`}
            className="btn-primary px-5 py-2 font-semibold"
          >
            {t("nav.signIn")}
          </Link>
          <Link href="/register" className="btn-secondary px-5 py-2 font-semibold">
            {t("nav.register")}
          </Link>
        </div>
      </div>
    );
  }

  const localized = localizedItem(item, locale);
  const [cover] = parseImages(item);
  const sold = isSold(item);
  // Sold to someone else: negotiation is closed. Sold to this buyer: the chat
  // stays open for delivery details and order questions.
  const closed = sold && !purchased;
  const currentPrice = effectivePrice(item);
  const savings = sold ? null : savingsForPrice(item.price, currentPrice);
  const buyNowLabel = t("item.buyNowPrice", { price: formatMYR(currentPrice) });
  const canSend = !sending && cooldown === 0 && draft.trim().length > 0;
  // Show the "thinking" bubble until reply text arrives, or while a tool runs.
  const lastMessage = messages[messages.length - 1];
  const replyStreaming = sending && lastMessage?.role === "assistant" && !!lastMessage.content;
  const showThinking = sending && (!replyStreaming || !!statusLabel);

  return (
    <div className="mx-auto flex max-w-3xl flex-col gap-4">
      <div className="flex items-center justify-between gap-3">
        <Link
          href={`/items/${item.item_id}`}
          className="inline-flex items-center gap-1 text-sm font-medium text-coffee underline hover:text-ink"
        >
          <ArrowLeft size={15} aria-hidden="true" />
          {t("chat.backToItem")}
        </Link>
        {!aiEnabled && (
          <span className="inline-flex items-center gap-1 border border-coffee bg-sand px-2 py-1 text-xs font-semibold text-ink">
            <User size={13} aria-hidden="true" />
            {t("chat.humanTakeover")}
          </span>
        )}
      </div>

      <div className="flex flex-wrap items-center gap-3 border border-tan bg-sand p-3">
        <div className="h-16 w-16 shrink-0 overflow-hidden border border-tan bg-cream">
          {cover ? (
            <img src={cover} alt="" className="h-full w-full object-cover" />
          ) : (
            <div className="flex h-full w-full items-center justify-center text-xs text-coffee">
              {t("card.noPhoto")}
            </div>
          )}
        </div>
        <div className="min-w-0 flex-1 basis-40">
          <h1 className="truncate text-lg font-bold text-ink">{localized.name}</h1>
          {!savings && (
            <p className="text-sm text-coffee">
              {t("chat.listedNegotiating", { price: formatMYR(item.price) })}
            </p>
          )}
        </div>
        <div className="flex w-full items-center justify-between gap-3 sm:block sm:w-auto sm:text-right">
          <div className="hidden items-center gap-1 whitespace-nowrap text-xs font-semibold uppercase tracking-wide text-coffee sm:flex sm:justify-end">
            <Tag size={13} aria-hidden="true" />
            {t("chat.currentPrice")}
          </div>
          <div aria-live="polite">
            <div className="flex flex-wrap items-baseline gap-x-2 sm:justify-end">
              {savings && (
                <span className="text-sm text-coffee">
                  <span className="sr-only">{t("chat.publicPrice")}: </span>
                  <s>{formatMYR(item.price)}</s>
                </span>
              )}
              <strong className={savings ? "text-lg font-bold text-emerald-800" : "text-lg font-bold text-ink"}>
                <span className="sr-only">{t("chat.currentPrice")}: </span>
                {formatMYR(currentPrice)}
              </strong>
            </div>
            {savings && (
              <span className="inline-flex bg-emerald-100 px-2 py-0.5 text-xs font-semibold text-emerald-800">
                {t("chat.priceSavings", {
                  amount: formatMYR(savings.amount),
                  percent: new Intl.NumberFormat(INTL_LOCALE[locale], {
                    style: "percent", maximumFractionDigits: 1,
                  }).format(savings.fraction),
                })}
              </span>
            )}
          </div>
          {!sold && (
            <button
              type="button"
              onClick={buyNow}
              disabled={checkoutPending}
              className="btn-primary inline-flex items-center gap-1 whitespace-nowrap px-3 py-1 text-xs font-semibold sm:mt-1"
            >
              {checkoutPending ? (
                <Loader2 size={13} className="animate-spin" aria-hidden="true" />
              ) : (
                <CreditCard size={13} aria-hidden="true" />
              )}
              {checkoutPending ? t("chat.starting") : buyNowLabel}
            </button>
          )}
        </div>
      </div>

      <div
        ref={scrollRef}
        className="h-[55vh] overflow-y-auto border border-tan bg-cream p-4"
      >
        {hasMore && (
          <div className="mb-3 text-center">
            <button
              type="button"
              onClick={onLoadOlder}
              disabled={loadingOlder}
              className="btn-secondary inline-flex items-center gap-1 px-3 py-1 text-xs font-semibold"
            >
              {loadingOlder ? (
                <Loader2 size={13} className="animate-spin" aria-hidden="true" />
              ) : (
                <History size={13} aria-hidden="true" />
              )}
              {loadingOlder ? t("chat.loadingOlder") : t("chat.loadOlder")}
            </button>
          </div>
        )}

        {messages.length === 0 && !sending && (
          <p className="flex items-start gap-2 border border-tan bg-sand px-4 py-3 text-sm text-ink">
            <Bot size={18} aria-hidden="true" className="mt-0.5 shrink-0 text-coffee" />
            <span>{t("chat.empty")}</span>
          </p>
        )}

        <ul className="flex flex-col gap-3">
          {messages.map((message) =>
            // The streaming reply shows as the status bubble until text arrives.
            message.role === "assistant" && !message.content ? null : message.role === "system" ? (
              <li
                key={message.id}
                className="mx-auto max-w-[90%] text-center text-xs font-semibold text-coffee"
              >
                — {message.content} —
              </li>
            ) : (
              <li
                key={message.id}
                className={`chat-bubble ${
                  message.role === "user"
                    ? "chat-bubble--buyer"
                    : "chat-bubble--seller"
                }`}
              >
                <div className="mb-1 flex items-center gap-1 text-xs font-semibold uppercase tracking-wide opacity-80">
                  {message.role === "user" ? (
                    <>
                      <User size={12} aria-hidden="true" />
                      {t("chat.you")}
                    </>
                  ) : (
                    <>
                      <Bot size={12} aria-hidden="true" />
                      {t("chat.agent")}
                    </>
                  )}
                </div>
                <MessageContent content={message.content} fallbackPrice={currentPrice} />
              </li>
            ),
          )}

          {showThinking && (
            <li className="chat-bubble chat-bubble--seller">
              <span className="chat-muted">
                {statusLabel && STATUS_KEYS[statusLabel] ? t(STATUS_KEYS[statusLabel]) : t("chat.typing")}
              </span>
            </li>
          )}

          {sellerTyping && !sending && (
            <li className="chat-bubble chat-bubble--seller">
              <span className="chat-muted">{t("chat.sellerTyping")}</span>
            </li>
          )}
        </ul>
      </div>

      {(errorText || checkoutError) && (
        <p
          role="alert"
          className="flex items-center gap-2 border border-bark bg-sand px-4 py-2 text-sm font-medium text-ink"
        >
          <AlertCircle size={16} aria-hidden="true" className="shrink-0" />
          {errorText || checkoutError}
        </p>
      )}

      {sold && (
        <div className="flex flex-wrap items-center justify-between gap-3 border border-coffee bg-sand px-4 py-3">
          <p className="text-sm font-semibold text-ink">
            {purchased
              ? orderStatus === "shipped" || orderStatus === "delivered"
                ? t("chat.shipped")
                : orderStatus === "confirmed"
                  ? t("chat.confirmed")
                  : t("chat.bought")
              : t("chat.soldClosed")}
          </p>
        </div>
      )}

      <form onSubmit={onSend} className="flex gap-2">
        <input
          ref={inputRef}
          className="input-base flex-1"
          value={draft}
          placeholder={
            closed
              ? t("chat.placeholderSold")
              : purchased
                ? t("chat.placeholderReply")
              : cooldown > 0
                ? t("chat.placeholderWait", { seconds: cooldown })
                : t("chat.placeholder")
          }
          onChange={(event) => onDraftChange(event.target.value)}
          disabled={sending || closed || cooldown > 0}
        />
        <button
          type="submit"
          className="btn-primary inline-flex items-center gap-2 px-5 py-2 font-semibold"
          disabled={!canSend || closed}
        >
          {sending ? (
            <Loader2 size={16} className="animate-spin" aria-hidden="true" />
          ) : (
            <Send size={16} aria-hidden="true" />
          )}
          {t("chat.send")}
        </button>
      </form>
    </div>
  );
}
