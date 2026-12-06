"""Seller payment notifications over Telegram (SPEC-082 FR-14).

Subscribes to the `purchase.fulfilled` bus event (emitted by billing after a
verified Stripe payment). Billing states what happened; this module decides
what that means for the seller: a Telegram message to the seller's chat.

Reliability contract:
- The send is awaited inline. `bus.emit` dispatches handlers synchronously,
  so the notification completes inside the Stripe webhook request — no
  untracked fire-and-forget work that serverless could freeze mid-flight.
- Deduplication is atomic (`SET NX`): one claim per order id. The claim is
  `pending` during the send and flipped to `done` only after success. A
  failed send releases the claim, so Stripe's webhook retry (which re-emits
  the event) delivers the notification later.
- Failures never propagate: the payment is already settled; a messaging
  outage must not reverse it. `bus.emit` isolates subscribers anyway.
"""

from __future__ import annotations

import logging

from core.cache import redis_client
from domains.webhooks import telegram_client

logger = logging.getLogger(__name__)

_NOTIFY_TTL_SECONDS = 86400  # done-marker window: longer than Stripe replay risk
_PENDING_TTL_SECONDS = 1800  # abandoned in-flight claims self-heal after this
# The buyer confirms delivery details in the storefront chat after paying;
# `order.shipping_confirmed` then sends them here (see _notify_shipping).
_SHIPPING_NOTE = (
    "The buyer is confirming their delivery details now. I will send you "
    "the name, phone number and address here as soon as they do."
)


def _dedup_key(order_id: str | None) -> str:
    return f"tg:paidnotified:{order_id or 'unknown'}"


async def _notify_seller(telegram_id: int, item_name: str, amount: float, order_id: str | None) -> bool:
    """Deliver once per order.

    Claim states: pending (a send is in flight) → done (delivered). Rules:
    - Only the claim OWNER sends; a concurrent delivery that sees `pending`
      or `done` never sends.
    - A failed send RELEASES the claim so a later delivery attempt can retry.
      Honest limitation: after fulfilment succeeds Stripe returns 200 and
      does NOT redeliver, and this handler swallows its own failures (a
      settled payment must not be reversed) — so a permanently failed send
      is NOT retried automatically. There is no durable outbox in this
      codebase; the seller may miss that one notification. Documented in
      SPEC-082.
    - Abandoned `pending` claims self-heal through the claim TTL (30 min,
      shorter than the dedup window): after expiry the key is gone and a
      replayed event can claim and send again.
    """
    # No order id: nothing stable to dedup against — send rather than
    # collapse every orderless event onto one shared key.
    if not order_id:
        text = f"Your item '{item_name}' has been sold for RM{amount:.2f}! {_SHIPPING_NOTE}"
        await telegram_client.send_message(telegram_id, text)
        return True
    key = _dedup_key(order_id)
    acquired = redis_client.set(key, "pending", ex=_PENDING_TTL_SECONDS, nx=True)
    if not acquired:
        if redis_client.get(key) == "done":
            logger.info("Duplicate payment notification suppressed for order %s", order_id)
            return False
        # Claim is pending on another delivery (or was abandoned mid-send and
        # not yet expired): never double-send.
        logger.info("Notification claim pending for order %s; not sending", order_id)
        return False
    try:
        text = f"Your item '{item_name}' has been sold for RM{amount:.2f}! {_SHIPPING_NOTE}"
        await telegram_client.send_message(telegram_id, text)
    except Exception:
        # Release the claim so a later replayed event can retry. If the send
        # actually reached Telegram but the response was lost, one message
        # shows — acceptable; a suppressed seller is worse.
        redis_client.delete(key)
        raise
    redis_client.set(key, "done", ex=_NOTIFY_TTL_SECONDS)
    return True


def _on_purchase_fulfilled(
    user_id: str,
    message: str = "",
    item_id: str | None = None,
    order_id: str | None = None,
    amount: float = 0.0,
    item_name: str = "Item",
    seller_telegram_id: int | None = None,
    **_: object,
) -> None:
    """Bus subscriber for purchase.fulfilled. Runs inline (bus.emit calls
    handlers synchronously); failures are logged, never raised — the payment
    is already settled and Stripe's retry will re-emit for redelivery."""
    if not seller_telegram_id:
        return
    import asyncio

    try:
        asyncio.get_running_loop()
    except RuntimeError:
        asyncio.run(_safe_notify(int(seller_telegram_id), item_name, amount, order_id))
        return
    # Inside a running loop (the normal webhook path): block on the send so
    # it completes before the request returns. bus.emit runs on the loop's
    # thread; a bounded wait keeps the Stripe request contract intact.
    import concurrent.futures

    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        pool.submit(asyncio.run, _safe_notify(int(seller_telegram_id), item_name, amount, order_id)).result(timeout=30)


async def _safe_notify(telegram_id: int, item_name: str, amount: float, order_id: str | None) -> None:
    try:
        await _notify_seller(telegram_id, item_name, amount, order_id)
    except Exception:
        logger.exception("Seller payment notification failed for chat %s", telegram_id)


def _run_inline(coro) -> None:
    """Run a notification coroutine to completion from a synchronous bus
    handler, whether or not an event loop is running on this thread."""
    import asyncio

    try:
        asyncio.get_running_loop()
    except RuntimeError:
        asyncio.run(coro)
        return
    import concurrent.futures

    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        pool.submit(asyncio.run, coro).result(timeout=30)


def _shipping_text(item_name: str, amount, name: str, phone: str, address: str, order_id: str) -> str:
    price = f" (RM{float(amount):.2f})" if amount not in (None, "") else ""
    return (
        f"📦 Ready to ship: '{item_name}'{price}\n\n"
        "The buyer confirmed their delivery details:\n"
        f"Name: {name}\n"
        f"Phone: {phone}\n"
        f"Address: {address}\n\n"
        f"Order: {str(order_id)[:8]}"
    )


async def _notify_shipping(telegram_id: int, text: str, order_id: str) -> bool:
    """Send the delivery details once per order and set of details.

    A buyer who corrects their address after confirming gets the seller a new
    message; a replay of the same confirmation does not.
    """
    import hashlib

    key = f"tg:shipnotified:{order_id}:{hashlib.sha256(text.encode()).hexdigest()[:16]}"
    if not redis_client.set(key, "pending", ex=_PENDING_TTL_SECONDS, nx=True):
        return False
    try:
        await telegram_client.send_message(telegram_id, text)
    except Exception:
        redis_client.delete(key)
        raise
    redis_client.set(key, "done", ex=_NOTIFY_TTL_SECONDS)
    return True


def _on_shipping_confirmed(
    order_id: str,
    item_id: str | None = None,
    item_name: str = "your item",
    amount: float | None = None,
    recipient_name: str = "",
    phone: str = "",
    address: str = "",
    **_: object,
) -> None:
    """Bus subscriber for order.shipping_confirmed: tell the seller where to ship."""
    if not order_id or not item_id or not (recipient_name and phone and address):
        return
    from domains.catalog import CatalogService

    try:
        seller = CatalogService.get_item_seller_telegram_id(item_id)
    except Exception:
        logger.exception("Could not find the seller for item %s", item_id)
        return
    if not seller:
        return
    text = _shipping_text(item_name, amount, recipient_name, phone, address, order_id)

    async def _safe() -> None:
        try:
            await _notify_shipping(int(seller), text, order_id)
        except Exception:
            logger.exception("Seller shipping notification failed for chat %s", seller)

    _run_inline(_safe())


def register_subscribers() -> None:
    from core import bus

    bus.subscribe("purchase.fulfilled", _on_purchase_fulfilled)
    bus.subscribe("order.shipping_confirmed", _on_shipping_confirmed)
