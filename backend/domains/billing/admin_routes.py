"""Admin order management: list orders, update status, mark seller payouts, and issue refunds."""

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException

from core.logger import logger
from core.schemas import OrderStatusUpdate, PayoutStatusUpdate
from domains.identity import IdentityService, SellerService, verify_admin, write_audit

router = APIRouter()

VALID_ORDER_STATUSES = ["pending_info", "confirmed", "shipped", "delivered", "cancelled", "refunded"]


def _notify_buyer_of_delivery(order: dict) -> dict:
    """Notify buyer when an order transitions to delivered."""
    from domains.billing.buyer import account_email
    from domains.billing.shipping_notice import shipment_chat_message, shipment_summary

    result = {"email": False, "chat": False}
    buyer_id = order.get("buyer_id")
    message = shipment_chat_message(order, delivered=True)

    try:
        from core.email_service import send_shipment_notice

        result["email"] = bool(
            send_shipment_notice(account_email(buyer_id), shipment_summary(order), delivered=True)
        )
    except Exception as e:
        logger.warning(f"Failed to send delivery email for order {order.get('id')}: {e}")

    if buyer_id:
        try:
            from core import bus
            from core.broadcast import broadcast_to_chat

            bus.emit("shipment.recorded", user_id=buyer_id, message=message, item_id=order.get("item_id"))
            broadcast_to_chat(buyer_id, message, role="ai", source="ai")
            result["chat"] = True
        except Exception as e:
            logger.warning(f"Failed to post delivery notice to chat for {buyer_id}: {e}")

    return result


@router.get("/orders")
def get_all_orders():
    """Get all orders with buyer email, seller identity, and payout status."""
    from core.connector import admin_supabase

    res = admin_supabase.table("orders").select("*").order("created_at", desc=True).execute()
    orders = res.data or []

    emails = {}
    try:
        for u in IdentityService.list_all_users(admin_supabase):
            emails[u.id] = u.email
    except Exception as e:
        logger.warning(f"Could not fetch users for order emails: {e}")

    # Resolve the consignment seller behind each order through its item. Orders
    # store item_id only; the item (catalog) holds seller_telegram_id and the
    # profile lives in telegram_sellers (identity). Go through those domains'
    # services rather than querying their tables from billing.
    seller_tid_by_item: dict[str, int] = {}
    item_ids = {o["item_id"] for o in orders if o.get("item_id")}
    if item_ids:
        from domains.catalog import CatalogService

        try:
            seller_tid_by_item = CatalogService.get_sellers_for_items(list(item_ids), admin_supabase)
        except Exception as e:
            logger.warning(f"Could not fetch items for order sellers: {e}")

    seller_profiles: dict[int, dict] = {}
    seller_ids = {tid for tid in seller_tid_by_item.values() if tid is not None}
    if seller_ids:
        try:
            for seller in SellerService.list_telegram_sellers(admin_supabase):
                tid = seller.get("telegram_id")
                if tid is not None:
                    seller_profiles[tid] = seller
        except Exception as e:
            logger.warning(f"Could not fetch seller profiles for orders: {e}")

    for o in orders:
        o["buyer_email"] = emails.get(o.get("buyer_id"))
        seller_tid = seller_tid_by_item.get(o.get("item_id"))
        seller = seller_profiles.get(seller_tid) if seller_tid is not None else None
        o["seller_telegram_id"] = seller_tid
        o["seller_username"] = seller.get("username") if seller else None
        o["seller_display_name"] = seller.get("display_name") if seller else None

    return orders


@router.get("/orders/{order_id}")
def get_order(order_id: str):
    """Get a single order by ID."""
    from core.connector import admin_supabase

    res = admin_supabase.table("orders").select("*").eq("id", order_id).execute()
    if not res.data:
        raise HTTPException(status_code=404, detail="Order not found")
    return res.data[0]


@router.put("/orders/{order_id}/status")
def update_order_status(order_id: str, request: OrderStatusUpdate, admin: dict = Depends(verify_admin)):
    """Update order status."""
    from core.connector import admin_supabase

    if request.status not in VALID_ORDER_STATUSES:
        raise HTTPException(status_code=400, detail=f"Invalid status. Must be one of: {VALID_ORDER_STATUSES}")

    existing = admin_supabase.table("orders").select("*").eq("id", order_id).execute()
    current = existing.data[0] if existing.data else None

    update_data = {"status": request.status}
    newly_delivered = request.status == "delivered" and (current or {}).get("status") != "delivered"
    if newly_delivered:
        update_data["delivered_at"] = datetime.now(UTC).isoformat()

    result = admin_supabase.table("orders").update(update_data).eq("id", order_id).execute()
    if not result.data:
        raise HTTPException(status_code=404, detail="Order not found")

    write_audit(admin.get("user_id"), admin.get("email"), f"order.status:{request.status}", order_id, admin.get("ip"))

    if newly_delivered:
        _notify_buyer_of_delivery({**(current or {}), **result.data[0]})

    return {"message": f"Order status updated to {request.status}"}


@router.patch("/orders/{order_id}/payout")
def update_order_payout(
    order_id: str,
    request: PayoutStatusUpdate | None = None,
    admin: dict = Depends(verify_admin),
):
    """Mark a consignment order payout to its Telegram seller as paid or pending."""
    from core.connector import admin_supabase

    target_status = (request.status if request else "paid").strip().lower()
    if target_status not in ("paid", "pending"):
        raise HTTPException(status_code=400, detail="Invalid payout status. Must be 'paid' or 'pending'.")

    update_data = {
        "seller_payout_status": target_status,
        "seller_paid_at": datetime.now(UTC).isoformat() if target_status == "paid" else None,
    }
    result = admin_supabase.table("orders").update(update_data).eq("id", order_id).execute()
    if not result.data:
        raise HTTPException(status_code=404, detail="Order not found")

    write_audit(admin.get("user_id"), admin.get("email"), f"order.payout:{target_status}", order_id, admin.get("ip"))
    return result.data[0]


@router.post("/orders/refund/{item_id}")
def refund_item(item_id: str, reason: str = None, admin: dict = Depends(verify_admin)):
    """Refund a paid item, releasing it back to the catalogue."""
    from domains.billing.refunds import process_refund

    result = process_refund(item_id, reason)
    if not result["success"]:
        raise HTTPException(status_code=400, detail=result["error"])

    write_audit(admin.get("user_id"), admin.get("email"), "order.refund", item_id, admin.get("ip"))
    return result
