// Render chat text. A server-issued Stripe link becomes a "Buy now" card.
//
// The AI writes the payment URL as a Markdown link or as plain text. Only
// Stripe Checkout / Payment Link hosts are rendered as a card — SPEC-058 says a
// payment URL must be server-issued, and the security rules require an
// allowlist before any external link is rendered. Everything else stays text.

import type { ReactNode } from "react";
import { CreditCard, ShieldCheck } from "lucide-react";
import { formatMYR } from "@/lib/format";
import { useI18n } from "@/lib/i18n";

const ALLOWED_LINK_HOSTS = new Set(["checkout.stripe.com", "buy.stripe.com"]);

// Courier tracking pages (backend/domains/catalog/shipping.py). These render
// as plain links, never as a payment card.
const TRACKING_HOSTS = new Set([
  "www.jtexpress.my",
  "track.pos.com.my",
  "www.ninjavan.co",
  "www.citylinkexpress.com",
  "ecommerceportal.dhl.com",
  "www.flashexpress.my",
  "web.gdexpress.com",
  "spx.com.my",
]);

function safeTrackingUrl(raw: string): string | null {
  try {
    const url = new URL(raw);
    if (url.protocol !== "https:") return null;
    return TRACKING_HOSTS.has(url.hostname.toLowerCase()) ? url.toString() : null;
  } catch {
    return null;
  }
}

function safeStripeUrl(raw: string): string | null {
  try {
    const url = new URL(raw);
    if (url.protocol !== "https:") return null;
    if (!ALLOWED_LINK_HOSTS.has(url.hostname.toLowerCase())) return null;
    return url.toString();
  } catch {
    return null;
  }
}

// Markdown link first, then a bare URL. The bare pattern stops at whitespace,
// quotes, and brackets; sentence punctuation is trimmed below.
const LINK_PATTERN = /\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)|https?:\/\/[^\s<>"'()]+/g;
const PRICE_PATTERN = /RM\s?(\d[\d,]*(?:\.\d{1,2})?)/i;

function priceFrom(text: string | undefined): number | null {
  if (!text) return null;
  const match = PRICE_PATTERN.exec(text);
  if (!match) return null;
  const value = Number(match[1].replace(/,/g, ""));
  return Number.isFinite(value) && value > 0 ? value : null;
}

// Streamed replies carry blank lines around status tokens; keep at most one
// empty line between paragraphs and none at the ends.
function tidy(text: string): string {
  return text.replace(/\r/g, "").replace(/\n{3,}/g, "\n\n").trim();
}

function BuyNowCard({ href, price }: { href: string; price: number | null }) {
  const { t } = useI18n();
  return (
    <div className="my-2 flex flex-col gap-3 border border-coffee bg-cream p-3 sm:flex-row sm:items-center sm:justify-between">
      <div>
        <p className="text-xs font-semibold uppercase tracking-wide text-coffee">
          {t("chat.dealAgreed")}
        </p>
        <p className="text-lg font-bold text-ink">
          {price !== null ? formatMYR(price) : t("chat.negotiatedPrice")}
        </p>
        <p className="flex items-center gap-1 text-xs text-coffee">
          <ShieldCheck size={12} aria-hidden="true" />
          {t("chat.securePayment")}
        </p>
      </div>
      <a
        href={href}
        rel="noopener noreferrer"
        className="btn-primary inline-flex items-center justify-center gap-2 px-4 py-2 text-sm font-semibold no-underline"
      >
        <CreditCard size={15} aria-hidden="true" />
        {price !== null ? t("item.buyNowPrice", { price: formatMYR(price) }) : t("chat.buyNow")}
      </a>
    </div>
  );
}

export function MessageContent({
  content,
  fallbackPrice = null,
}: {
  content: string;
  // The negotiated price, used when the link label carries no amount.
  fallbackPrice?: number | null;
}) {
  const { t } = useI18n();
  const text = tidy(content);
  const nodes: ReactNode[] = [];
  // Text and inline links between cards; flushed into one block at a card.
  let line: ReactNode[] = [];
  let buffer = "";
  let last = 0;
  let match: RegExpExecArray | null;
  LINK_PATTERN.lastIndex = 0;

  const pushText = () => {
    if (buffer) line.push(buffer);
    buffer = "";
  };

  // Plain text is flushed only around a card, so line breaks stay intact.
  const flush = () => {
    pushText();
    if (line.length && typeof line[0] === "string") line[0] = line[0].replace(/^\s*\n/, "");
    const end = line.length - 1;
    if (end >= 0 && typeof line[end] === "string") line[end] = (line[end] as string).replace(/\n\s*$/, "");
    const hasContent = line.some((part) => (typeof part === "string" ? part.trim() : true));
    if (hasContent) {
      nodes.push(
        <span key={`t${nodes.length}`} className="block whitespace-pre-line">
          {line}
        </span>,
      );
    }
    line = [];
  };

  while ((match = LINK_PATTERN.exec(text)) !== null) {
    const start = match.index;
    const markdownLabel = match[1];
    const markdownUrl = match[2];
    const bare = markdownUrl ? null : match[0];

    let rawUrl = markdownUrl ?? bare ?? "";
    let trailing = "";

    if (bare) {
      // A full stop or comma after a bare URL belongs to the sentence.
      const trimmed = bare.replace(/[.,;:!?*]+$/, "");
      trailing = bare.slice(trimmed.length);
      rawUrl = trimmed;
    }

    buffer += text.slice(last, start);
    last = start + match[0].length;

    const href = safeStripeUrl(rawUrl);
    if (href) {
      const before = text.slice(Math.max(0, start - 160), start);
      const price = priceFrom(markdownLabel) ?? priceFrom(before) ?? fallbackPrice;
      flush();
      nodes.push(<BuyNowCard key={`c${start}`} href={href} price={price} />);
      continue;
    }

    const tracking = safeTrackingUrl(rawUrl);
    if (tracking) {
      pushText();
      line.push(
        <a
          key={`l${start}`}
          href={tracking}
          target="_blank"
          rel="noopener noreferrer"
          className="font-semibold underline underline-offset-2"
        >
          {markdownLabel ?? t("chat.trackParcel")}
        </a>,
      );
      buffer += trailing;
      continue;
    }

    // Never link a host that is not on the allowlist.
    buffer += (markdownLabel ?? rawUrl) + trailing;
  }

  buffer += text.slice(last);
  flush();

  return <div className="break-words leading-relaxed">{nodes}</div>;
}
