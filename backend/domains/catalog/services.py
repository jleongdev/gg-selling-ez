"""
Catalog domain service (ADR-0002, SPEC-002).

The catalog's contract with the rest of the monolith. Every read or write of the
`items` table by another domain goes through here — `tests/test_domain_boundaries.py`
fails the build if one doesn't.
"""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime
from typing import Any

from core.connector import admin_supabase, user_supabase
from core.logger import logger
from core.pagination import fetch_all
from domains.catalog.items import (
    CONFIDENTIAL_ITEM_COLUMNS,
    PUBLIC_ITEM_COLUMNS,
    PUBLIC_ITEM_SELECT,
)


class CatalogService:
    """Exported domain service for the Catalog bounded context."""

    # --- public reads ------------------------------------------------------

    @staticmethod
    def get_public_item_by_id(item_id: str, supabase_client: Any = None) -> dict | None:
        """Fetch one item using the public column allowlist (SPEC-036). Soft-deleted excluded."""
        client = supabase_client or user_supabase
        try:
            res = client.table("items").select(PUBLIC_ITEM_SELECT).eq("id", item_id).is_("deleted_at", "null").execute()
            return res.data[0] if res and res.data else None
        except Exception:
            return None

    @staticmethod
    def get_item_card(item_id: str, supabase_client: Any = None) -> dict | None:
        """The fields the agent needs to talk about an item (SPEC-020 knowledge card)."""
        client = supabase_client or user_supabase
        try:
            res = (
                client.table("items")
                .select("name, description, price, condition, image_path")
                .eq("id", item_id)
                .execute()
            )
            return res.data[0] if res and res.data else None
        except Exception:
            return None

    @staticmethod
    def get_item_name(item_id: str, supabase_client: Any = None) -> str | None:
        """Lightweight lookup for an item's display name."""
        client = supabase_client or admin_supabase
        try:
            res = client.table("items").select("name").eq("id", item_id).execute()
            if res and res.data and res.data[0].get("name"):
                return res.data[0]["name"]
        except Exception as e:
            logger.debug(f"Failed to lookup item name for {item_id}: {e}")
        return None

    @staticmethod
    def get_item_status(item_id: str, supabase_client: Any = None) -> str | None:
        """Current lifecycle status ('available' / 'sold'), or None if unknown."""
        client = supabase_client or admin_supabase
        try:
            res = client.table("items").select("status").eq("id", item_id).execute()
            return res.data[0].get("status") if res and res.data else None
        except Exception:
            return None

    @staticmethod
    def get_checkout_snapshot(item_id: str, supabase_client: Any = None) -> dict | None:
        """The name/description/images/condition a checkout session shows the buyer."""
        client = supabase_client or admin_supabase
        try:
            res = client.table("items").select("name, description, image_path, condition").eq("id", item_id).execute()
            return res.data[0] if res and res.data else None
        except Exception:
            return None

    # --- confidential reads (service-role only) ----------------------------

    @staticmethod
    def get_item_with_floor_price(item_id: str, supabase_client: Any = None) -> dict | None:
        """
        Fetch an item INCLUDING `min_price`, the negotiation floor (SPEC-036,
        ADR-0009). Service-role only, and the result must never be splatted into
        a client response or an agent prompt.
        """
        client = supabase_client or admin_supabase
        try:
            res = client.table("items").select("*").eq("id", item_id).execute()
            return res.data[0] if res and res.data else None
        except Exception:
            return None

    @staticmethod
    def floor_price(item: dict) -> float:
        """The lowest price this item may sell for (SPEC-105).

        `min_price` is optional, and a seller who set none authorised no
        discount, so an unset floor is the listed price. A floor above the
        listing is a data-entry slip; clamp it rather than refuse every sale.
        """
        listed = float(item.get("price") or 0)
        floor = item.get("min_price")
        if floor is None or float(floor) <= 0:
            return listed
        return min(float(floor), listed)

    @staticmethod
    def get_live_item_with_floor_price(item_id: str, supabase_client: Any = None) -> dict | None:
        """As `get_item_with_floor_price`, but soft-deleted items are invisible."""
        client = supabase_client or admin_supabase
        try:
            res = client.table("items").select("*").eq("id", item_id).is_("deleted_at", "null").execute()
            return res.data[0] if res and res.data else None
        except Exception:
            return None

    # --- state changes -----------------------------------------------------

    @staticmethod
    def claim_item_as_sold(
        item_id: str,
        user_id: str,
        supabase_client: Any = None,
    ) -> tuple[bool, dict | None]:
        """
        Atomically transition an item from 'available' to 'sold' for buyer user_id
        (ADR-0001). Returns (True, item_row) if the claim was won, or
        (False, current_row) if it was lost — current_row is None if the item is gone.

        This method deliberately does NOT catch database errors, and callers must
        not add a blanket `except` around it. `False` means "another buyer holds
        this item", and `domains.billing.fulfillment` answers a lost claim by
        REFUNDING the payment. Swallowing a transient PostgREST failure here would
        auto-refund a good payment on an item that is still available; letting it
        propagate makes the Stripe webhook return 5xx so the payment is redelivered.

        Cache invalidation stays with the caller (`_finalize_won_sale` already
        wraps it in its own try/except): a Redis round-trip inside this method
        could fail *after* the claim had committed and veto a completed sale.
        """
        client = supabase_client or admin_supabase
        claim = (
            client.table("items")
            .update({"status": "sold", "buyer_id": user_id})
            .eq("id", item_id)
            .eq("status", "available")
            .execute()
        )
        if claim.data:
            return True, claim.data[0]

        cur = client.table("items").select("status, buyer_id").eq("id", item_id).execute()
        return False, (cur.data[0] if cur.data else None)

    @staticmethod
    def release_item_to_available(item_id: str, supabase_client: Any = None) -> bool:
        """Put a refunded item back on the shelf (billing's refund path)."""
        client = supabase_client or admin_supabase
        try:
            client.table("items").update({"status": "available", "buyer_id": None}).eq("id", item_id).execute()
            return True
        except Exception as e:
            logger.warning(f"Could not release item {item_id} back to available: {e}")
            return False

    # --- search ------------------------------------------------------------

    @staticmethod
    def search_items(search_term: str, limit: int = 5, supabase_client: Any = None) -> list[dict]:
        """Search live items by name."""
        client = supabase_client or user_supabase
        try:
            res = (
                client.table("items")
                .select("id, name, price, condition, status")
                .is_("deleted_at", "null")
                .ilike("name", f"%{search_term}%")
                .limit(limit)
                .execute()
            )
            return res.data or []
        except Exception:
            return []

    @staticmethod
    def list_available_items(limit: int = 10, supabase_client: Any = None) -> list[dict]:
        """List available live items up to `limit`."""
        client = supabase_client or user_supabase
        try:
            res = (
                client.table("items")
                .select("id, name, price, condition, status")
                .eq("status", "available")
                .is_("deleted_at", "null")
                .limit(limit)
                .execute()
            )
            return res.data or []
        except Exception:
            return []

    # --- aggregates (admin dashboard) --------------------------------------

    @staticmethod
    def count_by_status(supabase_client: Any = None) -> dict[str, int]:
        """{status: count} over live items, for the cross-domain admin summary."""
        client = supabase_client or admin_supabase
        try:
            rows = fetch_all(lambda: client.table("items").select("status").is_("deleted_at", "null").order("id"))
        except Exception:
            return {}
        counts: dict[str, int] = {}
        for row in rows:
            key = row.get("status") or "unknown"
            counts[key] = counts.get(key, 0) + 1
        return counts

    # --- Telegram seller consignment CRUD ----------------------------------

    @staticmethod
    def _require_seller_telegram_id(seller_telegram_id: int | None) -> int:
        if seller_telegram_id is None or isinstance(seller_telegram_id, bool) or int(seller_telegram_id) <= 0:
            raise ValueError("seller_telegram_id must be a positive integer")
        return int(seller_telegram_id)

    @staticmethod
    def get_item_seller_telegram_id(item_id: str, supabase_client: Any = None) -> int | None:
        """Look up the Telegram seller ID for an item, or None for legacy admin items."""
        client = supabase_client or admin_supabase
        try:
            res = client.table("items").select("seller_telegram_id").eq("id", item_id).limit(1).execute()
            if res and res.data:
                return res.data[0].get("seller_telegram_id")
        except Exception as e:
            logger.debug(f"Failed to lookup seller_telegram_id for {item_id}: {e}")
        return None

    @staticmethod
    def get_sellers_for_items(item_ids: list[str], supabase_client: Any = None) -> dict[str, int | None]:
        """Map item id -> seller_telegram_id for many items in one query.

        Legacy admin items have no seller, so they map to None. Callers that need
        seller identity for a whole order list use this instead of a per-item lookup.
        """
        ids = [item_id for item_id in item_ids if item_id]
        if not ids:
            return {}
        client = supabase_client or admin_supabase
        try:
            res = client.table("items").select("id, seller_telegram_id").in_("id", ids).execute()
            return {row["id"]: row.get("seller_telegram_id") for row in res.data or []}
        except Exception as e:
            logger.debug(f"Failed to batch lookup seller_telegram_id for items: {e}")
            return {}

    @staticmethod
    def create_item_for_seller(
        seller_telegram_id: int,
        payload: dict[str, Any],
        image_paths: dict[str, str] | None = None,
        supabase_client: Any = None,
    ) -> dict:
        """Create a storefront item owned by a Telegram seller (fail-closed)."""
        tid = CatalogService._require_seller_telegram_id(seller_telegram_id)
        client = supabase_client or admin_supabase
        item_id = str(payload.get("id") or uuid.uuid4())
        item_data: dict[str, Any] = {
            "id": item_id,
            "name": payload["name"],
            "price": float(payload["price"]),
            "description": payload.get("description") or "",
            "condition": payload.get("condition") or "Good",
            "image_path": json.dumps(image_paths or {}),
            "status": "available",
            "seller_telegram_id": tid,
            "created_at": datetime.now(UTC).isoformat(),
        }
        if payload.get("min_price") is not None:
            item_data["min_price"] = float(payload["min_price"])
        if payload.get("translations") is not None:
            item_data["translations"] = payload["translations"]

        from core.cache import invalidate_item_cache

        res = client.table("items").insert(item_data).execute()
        invalidate_item_cache()
        return res.data[0] if res and res.data else item_data

    @staticmethod
    def list_items_by_seller(seller_telegram_id: int, supabase_client: Any = None) -> list[dict]:
        """List all non-deleted items owned by a Telegram seller (fail-closed)."""
        tid = CatalogService._require_seller_telegram_id(seller_telegram_id)
        client = supabase_client or admin_supabase
        res = (
            client.table("items")
            .select("id, name, description, condition, price, status, image_path, created_at, seller_telegram_id")
            .eq("seller_telegram_id", tid)
            .is_("deleted_at", "null")
            .order("created_at", desc=True)
            .execute()
        )
        return res.data or []

    @staticmethod
    def update_item_for_seller(
        seller_telegram_id: int,
        item_id: str,
        payload: dict[str, Any],
        supabase_client: Any = None,
    ) -> dict | None:
        """Update an item only if owned by seller_telegram_id (fail-closed)."""
        tid = CatalogService._require_seller_telegram_id(seller_telegram_id)
        if not item_id:
            raise ValueError("item_id is required")

        allowed = {"name", "description", "condition", "price", "min_price", "translations", "status"}
        updates = {k: v for k, v in payload.items() if k in allowed and v is not None}
        if not updates:
            return None
        updates["updated_at"] = datetime.now(UTC).isoformat()

        client = supabase_client or admin_supabase
        res = (
            client.table("items")
            .update(updates)
            .eq("id", item_id)
            .eq("seller_telegram_id", tid)
            .is_("deleted_at", "null")
            .execute()
        )
        if not res or not res.data:
            return None
        from core.cache import invalidate_item_cache

        invalidate_item_cache(item_id)
        return res.data[0]

    @staticmethod
    def delete_item_for_seller(
        seller_telegram_id: int,
        item_id: str,
        supabase_client: Any = None,
        *,
        hard: bool = False,
    ) -> bool:
        """Delete an item only if owned by seller_telegram_id (fail-closed).

        `hard=True` removes the row. Only pass it for an item with no orders:
        `orders.item_id` cascades, so removing a sold item would delete the
        buyer's order too. The default soft delete sets `deleted_at`, which
        hides the item everywhere but keeps order history intact.
        """
        tid = CatalogService._require_seller_telegram_id(seller_telegram_id)
        if not item_id:
            raise ValueError("item_id is required")

        client = supabase_client or admin_supabase
        if hard:
            query = client.table("items").delete()
        else:
            query = client.table("items").update({"deleted_at": datetime.now(UTC).isoformat()})
        res = query.eq("id", item_id).eq("seller_telegram_id", tid).is_("deleted_at", "null").execute()
        deleted = bool(res and res.data)
        if deleted:
            from core.cache import invalidate_item_cache

            invalidate_item_cache(item_id)
        return deleted


__all__ = [
    "CatalogService",
    "PUBLIC_ITEM_COLUMNS",
    "PUBLIC_ITEM_SELECT",
    "CONFIDENTIAL_ITEM_COLUMNS",
]
