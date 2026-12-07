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


def apply_saved_shipping_on_yes(user_id: str | None, item_id: str | None, message: str) -> str | None:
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
        pending = [o for o in BillingService.list_orders_for_buyer(user_id) if o.get("status") == "pending_info"]
    except Exception as e:  # noqa: BLE001 — fall back to the model's own flow
        logger.warning(f"Shipping auto-confirm could not list orders: {e}")
        return None
    if not pending:
        return None
    order = next((o for o in pending if item_id and str(o.get("item_id")) == str(item_id)), pending[0])

    saved = IdentityService.get_shipping_profile(user_id) or {}
    name, phone, address = saved.get("recipient_name"), saved.get("phone"), saved.get("shipping_address")
    source = "saved profile"
    if not (name and phone and address):
        # SPEC-091: no saved profile, so the buyer typed the details in this
        # chat and is now confirming them. Read them from what the buyer
        # wrote, instead of hoping the model calls the tool (it did not, on
        # prod: "Your order is all set" with nothing saved).
        details = extract_shipping_from_chat(user_id, order.get("created_at"))
        if not details:
            return None
        name, phone, address = details["recipient_name"], details["phone"], details["address"]
        source = "chat"

    from domains.negotiation.tools.payment import collect_shipping_info

    result = collect_shipping_info.func(order_id=str(order["id"]), recipient_name=name, phone=phone, address=address)
    if "Shipping information saved" not in (result or ""):
        logger.warning(f"Shipping auto-confirm did not save order {order.get('id')}: {result}")
        return None
    logger.info(f"Shipping auto-confirmed from {source} for order {order.get('id')}")
    return (
        "SYSTEM: The buyer confirmed their delivery details. The system has ALREADY saved them "
        f"to their order for {order.get('item_name') or 'the item'} and the order is now confirmed:\n"
        f"Name: {name}\nPhone: {phone}\nAddress: {address}\n"
        "Tell the buyer the order is confirmed and will ship to these details. "
        "Do NOT call collect_shipping_info again."
    )


# --- Details typed in the chat (SPEC-091) ------------------------------------

_EXTRACT_PROMPT = """You read a buyer's chat messages written after they paid for an item.
Return ONLY a JSON object with the delivery details the BUYER wrote:
{"recipient_name": string or null, "phone": string or null, "address": string or null}
Rules:
- Use only text from the buyer's messages. Never invent or complete a value.
- If the buyer corrected a value, use the latest one.
- "address" is the full postal address as written, joined into one line.
- Use null for anything the buyer did not give."""

_MIN_PHONE_DIGITS = 8
_MIN_ADDRESS_CHARS = 10


def _buyer_messages_since(user_id: str, since: str | None) -> list[str]:
    from core.connector import admin_supabase

    query = (
        admin_supabase.table("messages")
        .select("content,created_at")
        .eq("user_id", user_id)
        .eq("role", "human")
        .order("created_at")
    )
    if since:
        query = query.gte("created_at", since)
    rows = query.limit(30).execute().data or []
    return [str(r.get("content") or "").strip() for r in rows if str(r.get("content") or "").strip()]


def _valid_details(raw: dict, buyer_text: str) -> dict | None:
    name = str(raw.get("recipient_name") or "").strip()
    phone = str(raw.get("phone") or "").strip()
    address = str(raw.get("address") or "").strip()
    if not (name and phone and address):
        return None
    if sum(ch.isdigit() for ch in phone) < _MIN_PHONE_DIGITS or len(address) < _MIN_ADDRESS_CHARS:
        return None
    # Guard against invention: each value must appear in what the buyer typed.
    digits = "".join(ch for ch in buyer_text if ch.isdigit())
    phone_digits = "".join(ch for ch in phone if ch.isdigit())
    lowered = buyer_text.lower()
    if phone_digits[-8:] not in digits or name.lower() not in lowered:
        return None
    first_line = address.split(",")[0].strip().lower()
    if first_line and first_line not in lowered:
        return None
    return {"recipient_name": name, "phone": phone, "address": address}


def extract_shipping_from_chat(user_id: str, since: str | None) -> dict | None:
    """The name, phone and address the buyer typed after paying, or None."""
    import json

    from langchain_core.messages import HumanMessage, SystemMessage

    from domains.negotiation.llm_factory import get_chat_model

    try:
        buyer_messages = _buyer_messages_since(user_id, since)
    except Exception as e:  # noqa: BLE001
        logger.warning(f"Shipping extraction could not read the chat: {e}")
        return None
    if not buyer_messages:
        return None
    buyer_text = "\n".join(buyer_messages)
    try:
        reply = get_chat_model(temperature=0).invoke(
            [SystemMessage(content=_EXTRACT_PROMPT), HumanMessage(content=buyer_text)]
        )
        content = reply.content if isinstance(reply.content, str) else str(reply.content)
        start, end = content.find("{"), content.rfind("}")
        raw = json.loads(content[start : end + 1]) if start != -1 and end > start else {}
    except Exception as e:  # noqa: BLE001 — the model's own flow still runs
        logger.warning(f"Shipping extraction failed: {e}")
        return None
    return _valid_details(raw if isinstance(raw, dict) else {}, buyer_text)
