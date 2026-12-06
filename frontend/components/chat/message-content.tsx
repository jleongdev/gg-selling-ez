// Render chat text, turning server-issued Stripe links into anchors.
//
// The AI writes the payment URL as plain text (sometimes as a Markdown link).
// Only Stripe Checkout / Payment Link hosts become clickable — SPEC-058 says a
// payment URL must be server-issued, and the security rules require an
// allowlist before any external link is rendered. Everything else stays text.

import type { ReactNode } from "react";
import { ExternalLink } from "lucide-react";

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

export function MessageContent({ content }: { content: string }) {
  const nodes: ReactNode[] = [];
  let last = 0;
  let match: RegExpExecArray | null;
  LINK_PATTERN.lastIndex = 0;

  while ((match = LINK_PATTERN.exec(content)) !== null) {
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

    if (start > last) nodes.push(content.slice(last, start));

    const href = safeStripeUrl(rawUrl);
    if (href) {
      nodes.push(
        <a
          key={`${start}-${href}`}
          href={href}
          target="_blank"
          rel="noopener noreferrer"
          className="font-semibold text-coffee underline underline-offset-2 hover:text-ink"
        >
          {markdownLabel ?? rawUrl}
          <ExternalLink
            size={12}
            aria-hidden="true"
            className="ml-0.5 inline align-baseline"
          />
        </a>,
      );
    } else {
      // Never link a host that is not on the allowlist.
      nodes.push(markdownLabel ?? rawUrl);
    }

    if (trailing) nodes.push(trailing);
    last = start + match[0].length;
  }

  if (last < content.length) nodes.push(content.slice(last));

  return <p className="whitespace-pre-line break-words leading-relaxed">{nodes}</p>;
}
