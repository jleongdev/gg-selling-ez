"""Tests for the multi-seller Telegram consignment refactor (PRD-TERRY)."""

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from domains.catalog import CatalogService
from domains.identity import SellerService


def _mock_client(data=None):
    client = MagicMock()
    res = SimpleNamespace(data=data if data is not None else [])
    chain = client.table.return_value
    for method in ("select", "insert", "update", "upsert", "eq", "is_", "order", "limit"):
        getattr(chain, method).return_value = chain
    chain.execute.return_value = res
    return client, chain


# ---------------------------------------------------------------------------
# SellerService (domains/identity)
# ---------------------------------------------------------------------------


def test_seller_service_rejects_missing_telegram_id():
    with pytest.raises(ValueError):
        SellerService.upsert_telegram_seller(0)
    with pytest.raises(ValueError):
        SellerService.get_telegram_seller(None)
    with pytest.raises(ValueError):
        SellerService.update_seller_contact(-5, phone="0123456789")


def test_seller_service_upsert_get_and_update_contact():
    row = {"telegram_id": 12345, "username": "ali", "display_name": "Ali"}
    client, chain = _mock_client([row])

    created = SellerService.upsert_telegram_seller(12345, username="ali", display_name="Ali", supabase_client=client)
    assert created["telegram_id"] == 12345
    chain.upsert.assert_called_once()

    fetched = SellerService.get_telegram_seller(12345, supabase_client=client)
    assert fetched == row

    updated = SellerService.update_seller_contact(
        12345, phone="0123456789", email="ali@example.com", duitnow_id="0123456789", supabase_client=client
    )
    assert updated == row
    chain.update.assert_called_once()


# ---------------------------------------------------------------------------
# CatalogService seller-scoped CRUD (domains/catalog)
# ---------------------------------------------------------------------------


def test_catalog_service_seller_methods_fail_closed():
    with pytest.raises(ValueError):
        CatalogService.create_item_for_seller(0, {"name": "Bag", "price": 50})
    with pytest.raises(ValueError):
        CatalogService.list_items_by_seller(None)
    with pytest.raises(ValueError):
        CatalogService.update_item_for_seller(0, "item-1", {"price": 40})
    with pytest.raises(ValueError):
        CatalogService.delete_item_for_seller(0, "item-1")


def test_catalog_service_seller_crud(monkeypatch):
    monkeypatch.setattr("core.cache.invalidate_item_cache", lambda *a, **k: None)

    item_row = {
        "id": "item-uuid-1",
        "name": "Mechanical Keyboard",
        "price": 150.0,
        "seller_telegram_id": 999,
        "status": "available",
    }
    client, chain = _mock_client([item_row])

    created = CatalogService.create_item_for_seller(
        999,
        {"id": "item-uuid-1", "name": "Mechanical Keyboard", "price": 150, "min_price": 110},
        image_paths={"a.jpg": "items/item-uuid-1/a.jpg"},
        supabase_client=client,
    )
    assert created["seller_telegram_id"] == 999
    chain.insert.assert_called_once()

    listed = CatalogService.list_items_by_seller(999, supabase_client=client)
    assert listed == [item_row]

    updated = CatalogService.update_item_for_seller(999, "item-uuid-1", {"price": 135}, supabase_client=client)
    assert updated == item_row

    # Non-owner update/delete returns None / False when DB yields empty rows.
    empty_client, _ = _mock_client([])
    assert CatalogService.update_item_for_seller(888, "item-uuid-1", {"price": 100}, supabase_client=empty_client) is None
    assert CatalogService.delete_item_for_seller(888, "item-uuid-1", supabase_client=empty_client) is False

    assert CatalogService.delete_item_for_seller(999, "item-uuid-1", supabase_client=client) is True


# ---------------------------------------------------------------------------
# Billing admin payout route & fulfillment bus payload
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_admin_order_payout_endpoint(client, admin_user, patch_supabase, fake_supabase):
    admin_user()
    updated_order = {"id": "ord-1", "seller_payout_status": "paid"}
    (fake_supabase.table.return_value.update.return_value.eq.return_value.execute.return_value) = SimpleNamespace(
        data=[updated_order]
    )
    patch_supabase("core.connector", admin=fake_supabase)
    patch_supabase("domains.identity.admin_session", admin=fake_supabase)

    resp = await client.patch(
        "/admin/orders/ord-1/payout",
        json={"status": "paid"},
        cookies={"csrf_token": "tok-1"},
        headers={"X-CSRF-Token": "tok-1"},
    )
    assert resp.status_code == 200
    assert resp.json()["seller_payout_status"] == "paid"


@pytest.mark.asyncio
async def test_admin_order_payout_requires_auth(client):
    resp = await client.patch("/admin/orders/ord-1/payout", json={"status": "paid"})
    assert resp.status_code in (401, 403)


def test_fulfill_purchase_emits_seller_telegram_id(monkeypatch):
    from domains.billing import fulfillment

    fake_sb = MagicMock()
    monkeypatch.setattr(fulfillment, "admin_supabase", fake_sb)
    monkeypatch.setattr(fulfillment, "_get_or_create_order", lambda *a, **k: ("ord-77", "pending_info", "buyer-1"))
    monkeypatch.setattr(
        "domains.catalog.CatalogService.claim_item_as_sold",
        lambda *a, **k: (True, {"id": "item-77", "status": "sold", "buyer_id": "buyer-1"}),
    )
    monkeypatch.setattr("domains.catalog.CatalogService.get_item_seller_telegram_id", lambda *a, **k: 777888)
    monkeypatch.setattr(fulfillment, "broadcast_to_chat", lambda *a, **k: None)

    emitted = []
    monkeypatch.setattr(fulfillment.bus, "emit", lambda event, **kwargs: emitted.append((event, kwargs)))

    res = fulfillment.fulfill_purchase("item-77", "buyer-1", "pi_77", 120.0, item_name="Desk Lamp")
    assert res["status"] == "fulfilled"
    assert len(emitted) == 1
    event, payload = emitted[0]
    assert event == "purchase.fulfilled"
    assert payload["item_id"] == "item-77"
    assert payload["order_id"] == "ord-77"
    assert payload["amount"] == 120.0
    assert payload["seller_telegram_id"] == 777888
