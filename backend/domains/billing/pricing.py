"""
Negotiated-price resolution (SPEC-047).

A buyer who has haggled with the agent has a price that is lower than the
listing — cached by `evaluate_offer` in Redis, or locked into a pending Stripe
payment link. Every "what does this buyer actually pay?" surface must agree on
that number:

- `routes/items.py::_apply_discount` — the `discounted_price` shown on the item
  card, the item detail page and the chat header pin.
- `routes/payment.py::checkout` — the amount the **Buy Now** button charges.
  Before SPEC-047 this path ignored the negotiation entirely and charged the
  listed price, so a buyer who agreed RM900 in chat was billed RM1000 the moment
  they tapped Buy Now instead of the agent's pay link.

This module is the single place that logic lives.
"""

from decimal import Decimal

from core.logger import logger
from core.money import positive_myr


def valid_negotiated_price(quote: float | None, listed: Decimal, floor: Decimal) -> Decimal | None:
    if quote is None:
        return None
    try:
        price = positive_myr(quote)
    except ValueError:
        return None
    return price if floor <= price <= listed else None


def active_negotiated_price(user_id: str | None, item_id: str | None, *, strict: bool = False) -> float | None:
    """Read the current quote, with the pending link as a fallback after quote expiry."""
    if not user_id or not item_id:
        return None

    from core.cache import redis_client
    from domains.billing.payment_state import get_pending_payment

    try:
        cached = redis_client.get(f"negotiated_price:{user_id}:{item_id}")
        if cached is not None:
            return float(cached)
        pending = get_pending_payment(user_id, item_id)
        if pending and pending.get("agreed_price") is not None:
            return float(pending["agreed_price"])
    except Exception as e:  # pragma: no cover - defensive
        if strict:
            raise
        logger.debug(f"active_negotiated_price: lookup failed for {user_id}/{item_id}: {e}")
    return None
