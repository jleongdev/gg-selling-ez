"""Admin dashboard summary — application composition across domains."""

from fastapi import APIRouter

from domains.billing import BillingService
from domains.catalog import CatalogService
from domains.identity import IdentityService, SellerService
from domains.negotiation import NegotiationService

router = APIRouter()


@router.get("/summary")
def admin_summary():
    """Aggregate counts and consignment payout summary for the Admin Console."""
    items_by_status = CatalogService.count_by_status()
    orders_by_status, orders = BillingService.order_summary()

    items_total = sum(items_by_status.values())
    items_sold = items_by_status.get("sold", 0)
    payouts_paid = sum(1 for o in orders if o.get("seller_payout_status") == "paid")
    payouts_pending = sum(1 for o in orders if (o.get("seller_payout_status") or "pending") == "pending")

    return {
        "users": IdentityService.count_users(),
        "sellers_total": SellerService.count_sellers(),
        "conversations": NegotiationService.count_conversations(),
        "items_total": items_total,
        "items_available": items_total - items_sold,
        "items_sold": items_sold,
        "orders_total": len(orders),
        "orders_pending": orders_by_status.get("pending_info", 0),
        "orders_confirmed": orders_by_status.get("confirmed", 0),
        "orders_shipped": orders_by_status.get("shipped", 0),
        "orders_delivered": orders_by_status.get("delivered", 0),
        "payouts_pending": payouts_pending,
        "payouts_paid": payouts_paid,
        "sales_total": sum((o.get("amount") or 0) for o in orders),
    }
