"""A seller records that an order shipped (SPEC-086).

The seller sends the courier and tracking number from Telegram. This module
writes them on the order and tells the buyer the same facts twice: an email
and a line in their storefront chat, both with the tracking link. The wording
comes from `shipping_notice`, so the two cannot disagree.

Billing owns orders. The caller (the Telegram adapter) proves the seller owns
the item; this module re-checks that the order belongs to one of the items it
was given, so a wrong id can never ship someone else's order.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from core.connector import admin_supabase
from core.logger import logger

# A seller can ship an order once the buyer's address is in. A shipped order
# can be shipped again to correct the courier or tracking number.
SHIPPABLE_STATUSES = ("confirmed", "shipped")


def list_orders_for_items(item_ids: list[str], supabase_client: Any = None) -> list[dict]:
    """Orders for these items, newest first. Empty input reads nothing."""
    ids = [str(i) for i in item_ids if i]
    if not ids:
        return []
    client = supabase_client or admin_supabase
    res = client.table("orders").select("*").in_("item_id", ids).order("created_at", desc=True).execute()
    return res.data or []


def _notify_buyer(order: dict) -> dict:
    """Email and chat the buyer that the order shipped. Never raises."""
    from core import bus
    from core.broadcast import broadcast_to_chat
    from domains.billing.buyer import account_email
    from domains.billing.shipping_notice import shipment_chat_message, shipment_summary

    result = {"email": False, "chat": False}
    buyer_id = order.get("buyer_id")
    try:
        from core.email_service import send_shipment_notice

        result["email"] = bool(send_shipment_notice(account_email(buyer_id), shipment_summary(order), delivered=False))
    except Exception as e:  # noqa: BLE001 — the shipment is recorded either way
        logger.warning(f"Shipment email failed for order {order.get('id')}: {e}")
    if buyer_id:
        message = shipment_chat_message(order)
        try:
            # Persisted by the negotiation subscriber first, then pushed live.
            bus.emit("shipment.recorded", user_id=buyer_id, message=message, item_id=order.get("item_id"))
            broadcast_to_chat(buyer_id, message, role="ai", source="ai")
            result["chat"] = True
        except Exception as e:  # noqa: BLE001
            logger.warning(f"Shipment chat notice failed for buyer {buyer_id}: {e}")
    return result


def record_shipment(
    order_id: str,
    allowed_item_ids: list[str],
    courier: str,
    tracking_number: str,
    supabase_client: Any = None,
) -> dict:
    """Mark an order shipped and tell the buyer.

    Returns {"ok", "error", "order", "email", "chat", "repeat"}. The same
    courier and number recorded twice updates nothing and notifies nobody.
    """
    from domains.catalog import normalise_courier, resolve_tracking_url

    client = supabase_client or admin_supabase
    courier = normalise_courier(courier)
    tracking_number = (tracking_number or "").strip()
    if not courier or not tracking_number:
        return {"ok": False, "error": "missing"}

    rows = client.table("orders").select("*").eq("id", order_id).limit(1).execute().data or []
    order = rows[0] if rows else None
    if not order or str(order.get("item_id")) not in {str(i) for i in allowed_item_ids}:
        return {"ok": False, "error": "not_found"}
    if order.get("status") not in SHIPPABLE_STATUSES:
        return {"ok": False, "error": "not_ready", "order": order}

    if (
        order.get("status") == "shipped"
        and order.get("courier") == courier
        and order.get("tracking_number") == tracking_number
    ):
        return {"ok": True, "order": order, "email": False, "chat": False, "repeat": True}

    update = {
        "status": "shipped",
        "courier": courier,
        "tracking_number": tracking_number,
        "tracking_url": resolve_tracking_url(courier, tracking_number),
        "shipped_at": order.get("shipped_at") or datetime.now(UTC).isoformat(),
    }
    saved = client.table("orders").update(update).eq("id", order_id).execute().data or []
    if not saved:
        return {"ok": False, "error": "not_found"}
    order = {**order, **saved[0]}
    logger.info(f"Order {order_id} shipped with {courier}")
    return {"ok": True, "order": order, "repeat": False, **_notify_buyer(order)}
