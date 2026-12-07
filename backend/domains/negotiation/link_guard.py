"""Only a payment link this server issued may reach the buyer (SPEC-088).

SPEC-056 #4 allowlisted the *host* a PayCard may point at. A model can invent
more than a host: observed in production, with the SPEC-087 trace proving no
tool ran,

    [Pay RM2500 Now](https://checkout.stripe.com/pay/<the item's own uuid>?price=2500)

The host is genuine, so it passed, and the buyer was shown the "Deal Agreed /
Secured by Stripe" tile over a URL that does not exist.

The server knows which URL it issued — `create_checkout_link` stores it in
`payment_state` — so that is what the agent's text is checked against. A link is
kept only if it matches exactly. Everything else is removed, including a link on
a trusted host, and including every link when no payment was ever created.
"""

import re

from core.logger import logger

# The same shape `frontend/app/utils/chatBlocks.ts` looks for when it decides
# whether to render a PayCard.
PAY_LINK_RE = re.compile(r"\[([^\]]*)\]\((https?://[^\s)]+)\)")

# Said in place of a link the agent invented. Silence would be worse: the
# sentences around it usually still say "here's your link", and a buyer left
# looking for one that is not there will assume the app is broken rather than
# that nothing was ever created.
STRIPPED_NOTICE = "(No payment link was created — ask me to generate one and I'll sort it out.)"


def issued_payment_urls(user_id: str | None, item_id: str | None) -> set[str]:
    """Every checkout URL this server has actually issued to this buyer.

    Scoped to the pair when an item is in context, and widened to the buyer's
    live links only when no item is in context — the agent can legitimately hand back a link
    created in an earlier turn whose item context has since been dropped.

    Returns an empty set on any failure: a cache hiccup must strip links, not
    trust them.
    """
    urls: set[str] = set()
    if not user_id:
        return urls

    try:
        from domains.billing import BillingService

        if item_id:
            # With an item in context, only that item's link may be shown.
            # Chat memory spans items, so the agent can otherwise repeat a
            # link issued for a different item (observed in e2e).
            pending = BillingService.get_pending_payment(user_id, item_id)
            if pending and pending.get("payment_url"):
                urls.add(str(pending["payment_url"]))
            return urls

        for entry in BillingService.get_active_payments_for_user(user_id) or []:
            url = entry.get("payment_url") if isinstance(entry, dict) else entry
            if url:
                urls.add(str(url))
    except Exception as e:  # noqa: BLE001 — fail closed
        logger.warning(f"Could not resolve issued payment links, stripping all: {e}")
        return set()

    return urls


def recover_payment_url(user_id: str | None, item_id: str | None) -> str | None:
    """Issue the real link when the model wrote one without calling the tool.

    Observed in the demo run: the buyer accepts the agent's counter, the agent
    says "Let me generate your checkout link…" and writes a link, but never calls
    `create_checkout_link`. The buyer then sees `STRIPPED_NOTICE` and must ask again.

    The server already records the price it quoted (`active_negotiated_price`),
    so it creates the link itself at that price. `create_checkout_link` still
    runs every check (floor, standing price, availability). Returns None when
    there is no recorded price or anything fails; the caller then strips.
    """
    if not user_id or not item_id:
        return None
    try:
        from domains.billing import BillingService

        from . import context
        from .tools.payment import create_checkout_link

        # The tool reads the buyer from the request context: never issue a link
        # for anyone other than the buyer this text is going to.
        if context.get_user_id() != user_id:
            return None
        price = BillingService.get_active_negotiated_price(user_id, item_id)
        if price is None:
            return None
        create_checkout_link.invoke({"item_id": item_id, "agreed_price": price})
        pending = BillingService.get_pending_payment(user_id, item_id)
        if pending and pending.get("payment_url"):
            logger.info(f"Issued the payment link the agent forgot to create: item_id={item_id} price=RM{price:.2f}")
            return str(pending["payment_url"])
    except Exception as e:  # noqa: BLE001 — fall back to stripping
        logger.warning(f"Could not recover a payment link, stripping: {e}")
    return None


def sanitize_payment_links(text: str, user_id: str | None, item_id: str | None) -> str:
    """Remove every markdown link whose URL this server did not issue.

    A fabricated link is first swapped for a real one when the buyer has a
    recorded agreed price (`recover_payment_url`).
    """
    if not text or "](" not in text:
        return text

    allowed = issued_payment_urls(user_id, item_id)
    recovered: list[str | None] = []

    def replace(match: re.Match) -> str:
        url = match.group(2)
        if url in allowed:
            return match.group(0)
        if not recovered:
            recovered.append(recover_payment_url(user_id, item_id))
        if recovered[0]:
            logger.warning(f"Replaced a payment link the server never issued: {url}")
            return f"[{match.group(1)}]({recovered[0]})"
        logger.warning(f"Stripped a payment link the server never issued: {url}")
        return STRIPPED_NOTICE

    return PAY_LINK_RE.sub(replace, text)


def split_safe_prefix(buffer: str) -> tuple[str, str]:
    """Split streamed text into (safe to emit now, hold back).

    A link cannot be validated until its URL is complete, and text cannot be
    unsent — so everything from an unclosed `[` onwards is held. Mirrors what
    `chatBlocks.ts` already does client-side for a half-written link, except
    here it is what stops a fabricated URL being shown at all.
    """
    opened = buffer.rfind("[")
    if opened == -1:
        return buffer, ""
    if ")" in buffer[opened:]:
        # Closed — `sanitize_payment_links` can judge it.
        return buffer, ""
    return buffer[:opened], buffer[opened:]
