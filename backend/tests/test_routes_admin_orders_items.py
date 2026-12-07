"""
Tests for the surviving admin routes: Orders read/status/refund, Dashboard summary,
and Items list/delete (admin-only endpoints).
"""

import json
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

import domains.billing.refunds as payment_refunds_module
import domains.catalog.items as items_module
from conftest import make_supabase_result

# ---------------------------------------------------------------------------
# Local composite fixture: patches BOTH connector.admin_supabase (used by
# the routes/admin/* modules' own lazy imports) and admin_session.admin_supabase (used
# by write_audit) with the same fake, since a successful mutation touches both.
# ---------------------------------------------------------------------------


@pytest.fixture
def admin_supabase(patch_supabase, fake_supabase):
    patch_supabase("core.connector", admin=fake_supabase)
    patch_supabase("domains.identity.admin_session", admin=fake_supabase)
    return fake_supabase


# ---------------------------------------------------------------------------
# GET /admin/orders
# ---------------------------------------------------------------------------


async def test_get_all_orders_success_with_buyer_email_enrichment(client, admin_user, admin_supabase):
    admin_user()
    orders_data = [
        {"id": "o1", "buyer_id": "u1", "amount": 100, "seller_payout_status": "pending"},
        {"id": "o2", "buyer_id": "u2", "amount": 50, "seller_payout_status": "paid"},
        {"id": "o3", "buyer_id": "ghost", "amount": 25},
        {"id": "o4", "buyer_id": None, "amount": 10},
    ]
    admin_supabase.table.return_value.select.return_value.order.return_value.execute.return_value = (
        make_supabase_result(orders_data)
    )
    users_response = [
        SimpleNamespace(id="u1", email="alice@example.com", user_metadata={"display_name": "Alice"}),
        SimpleNamespace(id="u2", email="bob@example.com", user_metadata={}),
    ]
    admin_supabase.auth.admin.list_users.return_value = users_response

    response = await client.get("/admin/orders")

    assert response.status_code == 200
    body = response.json()
    by_id = {o["id"]: o for o in body}
    assert by_id["o1"]["buyer_email"] == "alice@example.com"
    assert by_id["o2"]["buyer_email"] == "bob@example.com"
    assert by_id["o3"]["buyer_email"] is None
    assert by_id["o4"]["buyer_email"] is None


async def test_get_all_orders_attaches_seller_identity(client, admin_user, admin_supabase, monkeypatch):
    admin_user()
    orders_data = [{"id": "o1", "item_id": "i1", "buyer_id": "u1", "amount": 100}]
    admin_supabase.table.return_value.select.return_value.order.return_value.execute.return_value = (
        make_supabase_result(orders_data)
    )
    admin_supabase.auth.admin.list_users.return_value = [
        SimpleNamespace(id="u1", email="alice@example.com", user_metadata={}),
    ]

    from domains.catalog import CatalogService
    from domains.identity import SellerService

    monkeypatch.setattr(
        CatalogService,
        "get_sellers_for_items",
        staticmethod(lambda item_ids, supabase_client=None: {"i1": 555}),
    )
    monkeypatch.setattr(
        SellerService,
        "list_telegram_sellers",
        staticmethod(
            lambda supabase_client=None: [
                {"telegram_id": 555, "username": "fiza", "display_name": "Fiza"},
            ]
        ),
    )

    response = await client.get("/admin/orders")

    assert response.status_code == 200
    order = response.json()[0]
    assert order["buyer_email"] == "alice@example.com"
    assert order["seller_telegram_id"] == 555
    assert order["seller_username"] == "fiza"
    assert order["seller_display_name"] == "Fiza"


async def test_get_all_orders_enrichment_exception_still_returns_orders(client, admin_user, admin_supabase):
    admin_user()
    orders_data = [{"id": "o1", "buyer_id": "u1", "amount": 100}]
    admin_supabase.table.return_value.select.return_value.order.return_value.execute.return_value = (
        make_supabase_result(orders_data)
    )
    admin_supabase.auth.admin.list_users.side_effect = Exception("auth service down")

    response = await client.get("/admin/orders")

    assert response.status_code == 200
    body = response.json()
    assert len(body) == 1
    assert body[0]["id"] == "o1"
    assert body[0]["buyer_email"] is None


async def test_get_all_orders_empty(client, admin_user, admin_supabase):
    admin_user()
    admin_supabase.table.return_value.select.return_value.order.return_value.execute.return_value = (
        make_supabase_result([])
    )
    admin_supabase.auth.admin.list_users.return_value = []

    response = await client.get("/admin/orders")

    assert response.status_code == 200
    assert response.json() == []


# ---------------------------------------------------------------------------
# GET /admin/orders/{order_id}
# ---------------------------------------------------------------------------


async def test_get_order_found(client, admin_user, admin_supabase):
    admin_user()
    admin_supabase.table.return_value.select.return_value.eq.return_value.execute.return_value = make_supabase_result(
        [{"id": "order-1", "amount": 50}]
    )

    response = await client.get("/admin/orders/order-1")

    assert response.status_code == 200
    assert response.json() == {"id": "order-1", "amount": 50}


async def test_get_order_not_found(client, admin_user, admin_supabase):
    admin_user()
    admin_supabase.table.return_value.select.return_value.eq.return_value.execute.return_value = make_supabase_result(
        []
    )

    response = await client.get("/admin/orders/missing")

    assert response.status_code == 404
    assert response.json()["detail"] == "Order not found"


# ---------------------------------------------------------------------------
# PUT /admin/orders/{order_id}/status
# ---------------------------------------------------------------------------


async def test_update_order_status_invalid_status_400(client, admin_user, admin_supabase):
    admin_user()

    response = await client.put("/admin/orders/order-1/status", json={"status": "not-a-real-status"})

    assert response.status_code == 400
    assert "Invalid status" in response.json()["detail"]


async def test_update_order_status_success(client, admin_user, admin_supabase):
    admin_user()
    admin_supabase.table.return_value.update.return_value.eq.return_value.execute.return_value = make_supabase_result(
        [{"id": "order-1", "status": "confirmed"}]
    )

    response = await client.put("/admin/orders/order-1/status", json={"status": "confirmed"})

    assert response.status_code == 200
    assert response.json() == {"message": "Order status updated to confirmed"}
    admin_supabase.table.return_value.update.assert_called_with({"status": "confirmed"})
    # write_audit fired -- confirm the audit insert actually happened.
    admin_supabase.table.assert_any_call("admin_audit_log")


async def test_update_order_status_not_found_404(client, admin_user, admin_supabase):
    admin_user()
    admin_supabase.table.return_value.update.return_value.eq.return_value.execute.return_value = make_supabase_result(
        []
    )

    response = await client.put("/admin/orders/missing/status", json={"status": "confirmed"})

    assert response.status_code == 404
    assert response.json()["detail"] == "Order not found"


# ---------------------------------------------------------------------------
# GET /admin/summary
# ---------------------------------------------------------------------------


async def test_admin_summary_success(client, admin_user, admin_supabase):
    admin_user()
    admin_supabase.auth.admin.list_users.return_value = [SimpleNamespace(id="u1"), SimpleNamespace(id="u2")]
    # Audit SCL-2: every aggregate pages with `.range()` so the 1,000-row cap
    # cannot truncate it.
    items = admin_supabase.table.return_value.select.return_value.is_.return_value.order.return_value
    items.range.return_value.execute.return_value = make_supabase_result(
        [{"status": "available"}, {"status": "sold"}, {"status": "available"}]
    )
    orders = admin_supabase.table.return_value.select.return_value.order.return_value
    orders.range.return_value.execute.return_value = make_supabase_result(
        [
            {"status": "confirmed", "amount": 100, "seller_payout_status": "paid"},
            {"status": "pending_info", "amount": 50, "seller_payout_status": "pending"},
            {"status": "shipped", "amount": 25},
            {"status": "delivered", "amount": 10, "seller_payout_status": "paid"},
        ]
    )
    # Conversations come from the inbox function: one row per buyer.
    inbox = admin_supabase.rpc.return_value.order.return_value
    inbox.range.return_value.execute.return_value = make_supabase_result(
        [{"user_id": "c1"}, {"user_id": "c2"}, {"user_id": "c3"}]
    )

    response = await client.get("/admin/summary")

    assert response.status_code == 200
    assert response.json() == {
        "users": 2,
        "sellers_total": 0,
        "conversations": 3,
        "items_total": 3,
        "items_available": 2,
        "items_sold": 1,
        "orders_total": 4,
        "orders_pending": 1,
        "orders_confirmed": 1,
        "orders_shipped": 1,
        "orders_delivered": 1,
        "payouts_pending": 2,
        "payouts_paid": 2,
        "sales_total": 185,
    }


async def test_admin_summary_list_users_exception_falls_back_to_zero(client, admin_user, admin_supabase):
    admin_user()
    admin_supabase.auth.admin.list_users.side_effect = Exception("auth down")
    admin_supabase.table.return_value.select.return_value.is_.return_value.execute.return_value = make_supabase_result(
        []
    )
    admin_supabase.table.return_value.select.return_value.execute.side_effect = [
        make_supabase_result([]),
        make_supabase_result([]),
    ]

    response = await client.get("/admin/summary")

    assert response.status_code == 200
    body = response.json()
    assert body["users"] == 0
    assert body["items_total"] == 0
    assert body["orders_total"] == 0


# ---------------------------------------------------------------------------
# GET /admin/items
# ---------------------------------------------------------------------------


async def test_admin_list_items_success(client, admin_user, admin_supabase):
    admin_user()
    admin_supabase.table.return_value.select.return_value.is_.return_value.order.return_value.execute.return_value = (
        make_supabase_result([{"id": "item-1", "name": "Widget"}])
    )

    response = await client.get("/admin/items")

    assert response.status_code == 200
    assert response.json() == [{"id": "item-1", "name": "Widget"}]


async def test_admin_list_items_serves_photos_as_cdn_urls(client, admin_user, admin_supabase):
    """SPEC-108: the console renders and edits URLs; the row holds keys."""
    admin_user()
    admin_supabase.table.return_value.select.return_value.is_.return_value.order.return_value.execute.return_value = (
        make_supabase_result([{"id": "item-1", "image_path": json.dumps({"a.jpeg": "items/item-1/a.jpeg"})}])
    )

    response = await client.get("/admin/items")

    assert json.loads(response.json()[0]["image_path"]) == {"a.jpeg": "https://cdn.example.test/items/item-1/a.jpeg"}


async def test_admin_list_items_empty(client, admin_user, admin_supabase):
    admin_user()
    admin_supabase.table.return_value.select.return_value.is_.return_value.order.return_value.execute.return_value = (
        make_supabase_result(None)
    )

    response = await client.get("/admin/items")

    assert response.status_code == 200
    assert response.json() == []


# ---------------------------------------------------------------------------
# DELETE /admin/items/{item_id}
# ---------------------------------------------------------------------------


async def test_admin_delete_item_success(client, admin_user, admin_supabase, monkeypatch):
    admin_user()
    monkeypatch.setattr(items_module, "delete_item", MagicMock(return_value=True))

    response = await client.delete("/admin/items/item-1")

    assert response.status_code == 200
    assert response.json() == {"message": "Item deleted successfully"}
    admin_supabase.table.assert_any_call("admin_audit_log")


async def test_admin_delete_item_not_found_404(client, admin_user, admin_supabase, monkeypatch):
    admin_user()
    monkeypatch.setattr(items_module, "delete_item", MagicMock(return_value=False))

    response = await client.delete("/admin/items/missing")

    assert response.status_code == 404
    assert response.json()["detail"] == "Item not found or delete failed"


# ---------------------------------------------------------------------------
# Auth gate sanity check (bonus): the whole `protected` router requires a
# valid admin session cookie -- confirms /admin/orders isn't accidentally
# reachable without the verify_admin dependency doing its job.
# ---------------------------------------------------------------------------


async def test_admin_orders_requires_admin_session_401(client):
    response = await client.get("/admin/orders")

    assert response.status_code == 401


# ---------------------------------------------------------------------------
# POST /admin/orders/refund/{item_id}  (SPEC-056 #1)
#
# Refunds used to live on `routes/payment.py` as POST /payment/refund/{item_id}
# with `Depends(verify_admin)` and nothing else. Every other mutating admin
# action goes through `routes/admin/__init__.py`'s `protected` router, which
# carries `verify_csrf_token` as well — so the single most financially
# consequential admin action was the one endpoint outside the CSRF invariant.
#
# `verify_csrf_token` short-circuits when there is no session cookie (verify_admin
# would reject that request anyway), so these tests plant a real `admin_sid`
# cookie and the matching Redis token to reach the comparison.
# ---------------------------------------------------------------------------


def _admin_session_with_csrf(client, sid="sid-refund", token="csrf-token-refund"):
    from core.cache import redis_client
    from core.env import ADMIN_SESSION_TTL

    redis_client.setex(f"csrf:{sid}", ADMIN_SESSION_TTL, token)
    client.cookies.set("admin_sid", sid)
    return token


async def test_refund_rejects_a_request_without_the_csrf_header(client, admin_user, admin_supabase, monkeypatch):
    admin_user()
    _admin_session_with_csrf(client)
    called = []
    monkeypatch.setattr(
        payment_refunds_module,
        "process_refund",
        lambda item_id, reason: called.append(item_id) or {"success": True},
    )

    response = await client.post("/admin/orders/refund/item-1")

    assert response.status_code == 403
    assert called == [], "the refund must not run when CSRF verification fails"


async def test_refund_rejects_a_forged_csrf_header(client, admin_user, admin_supabase, monkeypatch):
    admin_user()
    _admin_session_with_csrf(client)
    monkeypatch.setattr(
        payment_refunds_module,
        "process_refund",
        lambda item_id, reason: {"success": True},
    )

    response = await client.post("/admin/orders/refund/item-1", headers={"X-CSRF-Token": "guessed-wrong"})

    assert response.status_code == 403


async def test_refund_succeeds_with_a_valid_csrf_token(client, admin_user, admin_supabase, monkeypatch):
    admin_user()
    token = _admin_session_with_csrf(client)
    seen = {}

    def fake_process_refund(item_id, reason):
        seen["item_id"], seen["reason"] = item_id, reason
        return {"success": True, "refund_id": "re_1", "amount_refunded": 100}

    monkeypatch.setattr(payment_refunds_module, "process_refund", fake_process_refund)

    response = await client.post(
        "/admin/orders/refund/item-1",
        params={"reason": "requested_by_customer"},
        headers={"X-CSRF-Token": token},
    )

    assert response.status_code == 200
    assert response.json()["refund_id"] == "re_1"
    assert seen == {"item_id": "item-1", "reason": "requested_by_customer"}


async def test_refund_failure_returns_400(client, admin_user, admin_supabase, monkeypatch):
    admin_user()
    token = _admin_session_with_csrf(client)
    monkeypatch.setattr(
        payment_refunds_module,
        "process_refund",
        lambda item_id, reason: {"success": False, "error": "No transaction found"},
    )

    response = await client.post("/admin/orders/refund/item-1", headers={"X-CSRF-Token": token})

    assert response.status_code == 400
    assert response.json()["detail"] == "No transaction found"


async def test_refund_writes_an_audit_entry(client, admin_user, admin_supabase, monkeypatch):
    admin_user()
    token = _admin_session_with_csrf(client)
    monkeypatch.setattr(
        payment_refunds_module,
        "process_refund",
        lambda item_id, reason: {"success": True, "refund_id": "re_9"},
    )
    audited = []
    monkeypatch.setattr(
        "domains.billing.admin_routes.write_audit",
        lambda *args, **kwargs: audited.append(args),
    )

    await client.post("/admin/orders/refund/item-1", headers={"X-CSRF-Token": token})

    assert audited and audited[0][2] == "order.refund"


async def test_the_old_unprotected_refund_route_is_gone(client, admin_user, monkeypatch):
    """The whole point of the move: /payment/refund/* must no longer exist."""
    admin_user()
    monkeypatch.setattr(
        payment_refunds_module,
        "process_refund",
        lambda item_id, reason: {"success": True},
    )

    response = await client.post("/payment/refund/item-1")

    assert response.status_code == 404
