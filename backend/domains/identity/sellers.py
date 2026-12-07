"""Telegram seller identity management (consignment sellers)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from core.connector import admin_supabase


def _require_telegram_id(telegram_id: int | None) -> int:
    """Fail closed when telegram_id is missing or invalid."""
    if telegram_id is None or isinstance(telegram_id, bool) or int(telegram_id) <= 0:
        raise ValueError("telegram_id must be a positive integer")
    return int(telegram_id)


class SellerService:
    """Exported service for managing Telegram seller profiles."""

    @staticmethod
    def upsert_telegram_seller(
        telegram_id: int,
        username: str | None = None,
        display_name: str | None = None,
        supabase_client: Any = None,
    ) -> dict:
        """Create or update a Telegram seller record."""
        tid = _require_telegram_id(telegram_id)
        client = supabase_client or admin_supabase
        row: dict[str, Any] = {
            "telegram_id": tid,
            "updated_at": datetime.now(UTC).isoformat(),
        }
        if username is not None:
            row["username"] = username
        if display_name is not None:
            row["display_name"] = display_name

        res = client.table("telegram_sellers").upsert(row, on_conflict="telegram_id").execute()
        return res.data[0] if res and res.data else row

    @staticmethod
    def get_telegram_seller(telegram_id: int, supabase_client: Any = None) -> dict | None:
        """Fetch a Telegram seller profile by telegram_id (fail-closed)."""
        tid = _require_telegram_id(telegram_id)
        client = supabase_client or admin_supabase
        res = client.table("telegram_sellers").select("*").eq("telegram_id", tid).limit(1).execute()
        return res.data[0] if res and res.data else None

    @staticmethod
    def update_seller_contact(
        telegram_id: int,
        phone: str | None = None,
        email: str | None = None,
        duitnow_id: str | None = None,
        supabase_client: Any = None,
    ) -> dict | None:
        """Update optional contact and payout details for a Telegram seller."""
        tid = _require_telegram_id(telegram_id)
        client = supabase_client or admin_supabase
        updates: dict[str, Any] = {"updated_at": datetime.now(UTC).isoformat()}
        if phone is not None:
            updates["phone"] = phone
        if email is not None:
            updates["email"] = email
        if duitnow_id is not None:
            updates["duitnow_id"] = duitnow_id

        res = client.table("telegram_sellers").update(updates).eq("telegram_id", tid).execute()
        return res.data[0] if res and res.data else None

    @staticmethod
    def get_seller_public_info(telegram_id: int, supabase_client: Any = None) -> dict | None:
        """Return safe storefront attribution fields for a Telegram seller."""
        if telegram_id is None or isinstance(telegram_id, bool) or int(telegram_id) <= 0:
            return None
        client = supabase_client or admin_supabase
        res = (
            client.table("telegram_sellers")
            .select("telegram_id, username, display_name, phone")
            .eq("telegram_id", int(telegram_id))
            .limit(1)
            .execute()
        )
        return res.data[0] if res and res.data else None

    @staticmethod
    def set_seller_language(telegram_id: int, language: str, supabase_client: Any = None) -> dict | None:
        """Persist a seller's preferred conversation language (SPEC-086).

        Valid values: en / zh / ms. The column is additive (migration
        20261205000000); if the column is absent (migration not yet applied),
        the update fails and None is returned — callers must handle that
        honestly rather than claiming the preference was saved.
        """
        tid = _require_telegram_id(telegram_id)
        if language not in ("en", "zh", "ms"):
            raise ValueError("language must be one of: en, zh, ms")
        client = supabase_client or admin_supabase
        res = (
            client.table("telegram_sellers")
            .update({"preferred_language": language, "updated_at": datetime.now(UTC).isoformat()})
            .eq("telegram_id", tid)
            .execute()
        )
        return res.data[0] if res and res.data else None

    @staticmethod
    def list_telegram_sellers(supabase_client: Any = None) -> list[dict]:
        """List all Telegram consignment sellers, newest first."""
        client = supabase_client or admin_supabase
        res = client.table("telegram_sellers").select("*").order("created_at", desc=True).execute()
        return res.data or []

    @staticmethod
    def count_sellers(supabase_client: Any = None) -> int:
        """Total registered Telegram sellers."""
        client = supabase_client or admin_supabase
        try:
            res = client.table("telegram_sellers").select("telegram_id", count="exact").execute()
            if getattr(res, "count", None) is not None:
                return int(res.count)
            return len(res.data or [])
        except Exception:
            return 0
