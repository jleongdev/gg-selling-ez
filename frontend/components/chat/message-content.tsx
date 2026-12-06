// Render chat text. A server-issued Stripe link becomes a "Buy now" card.
//
// The AI writes the payment URL as a Markdown link or as plain text. Only
// Stripe Checkout / Payment Link hosts are rendered as a card — SPEC-058 says a
// payment URL must be server-issued, and the security rules require an
// allowlist before any external link is rendered. Everything else stays text.

import type { ReactNode } from "react";
import { CreditCard, ShieldCheck } from "lucide-react";
import { formatMYR } from "@/lib/format";

const ALLOWED_LINK_HOSTS = new Set(["checkout.stripe.com", "buy.stripe.com"]);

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
  return (
    <div className="my-2 flex flex-col gap-3 border border-coffee bg-cream p-3 sm:flex-row sm:items-center sm:justify-between">
      <div>
        <p className="text-xs font-semibold uppercase tracking-wide text-coffee">
          Deal agreed
        </p>
        <p className="text-lg font-bold text-ink">
          {price !== null ? formatMYR(price) : "Negotiated price"}
        </p>
        <p className="flex items-center gap-1 text-xs text-coffee">
          <ShieldCheck size={12} aria-hidden="true" />
          Secure payment by Stripe · link valid for 3 days
        </p>
      </div>
      <a
        href={href}
        rel="noopener noreferrer"
        className="btn-primary inline-flex items-center justify-center gap-2 px-4 py-2 text-sm font-semibold no-underline"
      >
        <CreditCard size={15} aria-hidden="true" />
        Buy now{price !== null ? ` · ${formatMYR(price)}` : ""}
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
  const text = tidy(content);
  const nodes: ReactNode[] = [];
  let buffer = "";
  let last = 0;
  let match: RegExpExecArray | null;
  LINK_PATTERN.lastIndex = 0;

  // Plain text is flushed only around a card, so line breaks stay intact.
  const flush = () => {
    const value = buffer.replace(/^\s*\n|\n\s*$/g, "");
    if (value.trim()) {
      nodes.push(
        <span key={`t${nodes.length}`} className="block whitespace-pre-line">
          {value}
        </span>,
      );
    }
    buffer = "";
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

    // Never link a host that is not on the allowlist.
    buffer += (markdownLabel ?? rawUrl) + trailing;
  }

  buffer += text.slice(last);
  flush();

  return <div className="break-words leading-relaxed">{nodes}</div>;
}
