"""Save a buyer's confirmed delivery details without trusting the model (SPEC-085).

After payment the buyer is asked: "Reply yes to ship it there". The model was
left to call `collect_shipping_info` on that "yes" — and in practice it
sometimes answered "Your order is confirmed" without calling anything, leaving
the order at `pending_info` and the seller with no address. A sale must not
depend on the model's mood, so a plain affirmative is handled here, before the
model runs. The model is then told the details are saved, and only words it.
"""

from __future__ import annotations

import re

from core.logger import logger

# A short reply that only says yes, in English, Malay or Chinese.
_AFFIRMATIVE = re.compile(
    r"^(yes|yep|yeah|yup|ya|yah|ok|okay|sure|confirm(ed)?|correct|right|betul|boleh|setuju|"
    r"好|好的|是|是的|对|对的|可以|没问题|确认)\b",
    re.IGNORECASE,
)
_NEGATIVE = re.compile(r"\b(no|not|nope|tak|tidak|bukan|salah|wrong|change|tukar)\b|不|别|错", re.IGNORECASE)
_MAX_LEN = 60


def is_plain_affirmative(message: str | None) -> bool:
    text = (message or "").strip()
    if not text or len(text) > _MAX_LEN or any(ch.isdigit() for ch in text):
        return False
    if _NEGATIVE.search(text):
        return False
    return bool(_AFFIRMATIVE.match(text))


def apply_saved_shipping_on_yes(
    user_id: str | None, item_id: str | None, message: str, *, order_id: str | None = None
) -> str | None:
    """If this "yes" confirms saved details for an order awaiting them, save
    them now and return a SYSTEM note for the model. Otherwise None.

    Runs in the request's tool context (user_id set), so it goes through the
    same `collect_shipping_info` path as the model would: buyer-scoped write,
    status `confirmed`, and the `order.shipping_confirmed` event.
    """
    if not user_id or not is_plain_affirmative(message):
        return None
    from domains.billing import BillingService
    from domains.identity import IdentityService

    try:
        pending = [
            o
            for o in BillingService.list_orders_for_buyer(user_id)
            if o.get("status") == "pending_info" and (order_id is None or str(o.get("id")) == order_id)
        ]
    except Exception as e:  # noqa: BLE001 — fall back to the model's own flow
        logger.warning(f"Shipping auto-confirm could not list orders: {e}")
        return None
    if not pending:
        return None
    order = next((o for o in pending if str(o.get("item_id")) == str(item_id)), None) if item_id else pending[0]
    if not order:
        return None

    saved = IdentityService.get_shipping_profile(user_id) or {}
    name, phone, address = saved.get("recipient_name"), saved.get("phone"), saved.get("shipping_address")
    if not (name and phone and address):
        return None

    from domains.negotiation.tools.payment import collect_shipping_info

    result = collect_shipping_info.func(order_id=str(order["id"]), recipient_name=name, phone=phone, address=address)
    if "Shipping information saved" not in (result or ""):
        logger.warning(f"Shipping auto-confirm did not save order {order.get('id')}: {result}")
        return None
    logger.info(f"Shipping auto-confirmed from saved profile for order {order.get('id')}")
    return (
        "SYSTEM: The buyer confirmed their saved delivery details. The system has ALREADY saved them "
        f"to their order for {order.get('item_name') or 'the item'} and the order is now confirmed:\n"
        f"Name: {name}\nPhone: {phone}\nAddress: {address}\n"
        "Tell the buyer the order is confirmed and will ship to these details. "
        "Do NOT call collect_shipping_info again."
    )
