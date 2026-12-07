import json
from contextlib import asynccontextmanager
from unittest.mock import AsyncMock, MagicMock

import pytest
from langchain_core.messages import AIMessageChunk, HumanMessage

from core.cache import redis_client
from domains.billing import BillingService, webhooks
from domains.catalog import CatalogService
from domains.catalog import routes as catalog_routes
from domains.negotiation import context
from domains.negotiation.tools.negotiation import evaluate_offer
from domains.negotiation.tools.payment import create_checkout_link
from domains.webhooks import payment_notify


@pytest.fixture
def purchase(monkeypatch, fake_supabase, patch_supabase, fake_stripe):
    patch_supabase("domains.billing.fulfillment", admin=fake_supabase)
    monkeypatch.setattr("domains.billing.pay.get_stripe_client", lambda: fake_stripe)
    monkeypatch.setattr("domains.billing.fulfillment.get_stripe_client", lambda: fake_stripe)
    orders, transactions = MagicMock(), MagicMock()
    orders.insert.return_value.execute.return_value.data = [{"id": "order-1"}]
    fake_supabase.table.side_effect = {"orders": orders, "transactions": transactions}.__getitem__
    item = {"id": "item-1", "name": "Widget", "status": "available", "price": 50, "min_price": 30}
    monkeypatch.setattr(CatalogService, "get_item_with_floor_price", lambda *args, **kw: item)
    monkeypatch.setattr(CatalogService, "get_live_item_with_floor_price", lambda *args, **kw: item)
    monkeypatch.setattr(CatalogService, "get_item_seller_telegram_id", lambda *args, **kw: 123)
    claim = MagicMock(return_value=(True, item))
    monkeypatch.setattr(CatalogService, "claim_item_as_sold", claim)
    monkeypatch.setattr("domains.billing.routes._buyer_account_email", lambda _uid: None)
    monkeypatch.setattr("core.email_service.send_purchase_receipt", MagicMock())
    monkeypatch.setattr("core.email_service.send_seller_sale_alert", MagicMock())
    monkeypatch.setattr("domains.negotiation.memory.conversation_memory", MagicMock())
    send = AsyncMock()
    monkeypatch.setattr(payment_notify.telegram_client, "send_message", send)
    fake_stripe.v1.products.create.return_value.id = "prod_1"
    fake_stripe.v1.prices.create.return_value.id = "price_1"
    fake_stripe.v1.payment_links.create.return_value = MagicMock(id="plink_1", url="https://buy.stripe.com/test_link")
    fake_stripe.v1.checkout.sessions.create.return_value.url = "https://checkout.stripe.com/test_session"
    context.set_context(user_id="buyer-1", item_id="item-1")
    yield item, orders, transactions, claim, send
    context.set_context(user_id=None, item_id=None)
    context.pending_discount.set(None)


def _paid_session(metadata, amount_sen, link_id=None):
    return {
        "metadata": metadata,
        "payment_link": link_id,
        "amount_total": amount_sen,
        "currency": "myr",
        "payment_status": "paid",
        "payment_intent": "pi_test",
        "customer_details": {"email": "buyer@example.com"},
    }


@pytest.mark.parametrize(
    ("public", "floor", "agreed", "sen"), [(50, 30, 35, 3500), (35, 28, 28, 2800), (50, 30, 31.5, 3150)]
)
async def test_agreement_reaches_storefront_stripe_records_and_telegram(
    purchase,
    public,
    floor,
    agreed,
    sen,
    client,
    auth_user,
    fake_stripe,
    monkeypatch,
):
    item, orders, transactions, claim, send = purchase
    item.update(price=public, min_price=floor)
    auth_user("buyer-1")
    for turn in range(4 if agreed == floor else 1):
        result = evaluate_offer.func("item-1", agreed, messages=[HumanMessage(f"My final offer is RM{agreed:.2f}")])
        if turn == 3 or agreed != floor:
            assert result.startswith(f"ACCEPT: Offer of RM{agreed:.2f}")
    link = create_checkout_link.func("item-1", agreed, messages=[HumanMessage(f"I accept RM{agreed:.2f}")])
    assert "https://buy.stripe.com/test_link" in link
    assert fake_stripe.v1.prices.create.call_args.kwargs["params"]["unit_amount"] == sen
    link_params = fake_stripe.v1.payment_links.create.call_args.kwargs["params"]

    # Start a fresh listing request for each buyer, without using chat state in the client.
    storefront_db = MagicMock()
    storefront_db.table.return_value.select.return_value.eq.return_value.is_.return_value.execute.return_value.data = [
        item
    ]
    monkeypatch.setattr("core.connector.user_supabase", storefront_db)
    storefront_user = AsyncMock(return_value="buyer-1")
    monkeypatch.setattr(catalog_routes, "get_optional_user_id", storefront_user)
    buyer_item = (await client.get("/items/item-1")).json()
    assert buyer_item["discounted_price"] == agreed
    assert "min_price" not in buyer_item
    storefront_user.return_value = "buyer-2"
    other_item = (await client.get("/items/item-1")).json()
    assert other_item["price"] == public
    assert other_item.get("discounted_price") is None
    redis_client.setex("negotiated_price:buyer-2:item-1", 60, str(public - 1))
    assert (await client.get("/items/item-1")).json()["discounted_price"] == public - 1
    storefront_user.return_value = "buyer-1"
    assert (await client.get("/items/item-1")).json()["discounted_price"] == agreed

    displayed_sen = round(buyer_item["discounted_price"] * 100)
    response = await client.post("/payment/checkout", json={"item_id": "item-1", "expected_amount_sen": displayed_sen})
    assert response.status_code == 200
    session_params = fake_stripe.v1.checkout.sessions.create.call_args.kwargs["params"]
    assert session_params["line_items"][0]["price_data"]["unit_amount"] == sen

    session = _paid_session(link_params["metadata"], sen, "plink_1")
    result = webhooks.handle_checkout_completed({"data": {"object": session}})
    assert result["status"] == "fulfilled"
    claim.assert_called_once()
    assert orders.insert.call_args.args[0]["amount"] == agreed
    assert transactions.insert.call_args.args[0]["amount"] == agreed
    assert f"sold for RM{agreed:.2f}" in send.await_args.args[1]


@pytest.mark.parametrize("old_link", [None, "plink_1"])
def test_superseded_paid_checkout_is_refunded_before_item_claim(purchase, fake_stripe, old_link):
    _, orders, transactions, claim, send = purchase
    redis_client.setex("negotiated_price:buyer-1:item-1", 60, "35.00")
    assert "https://buy.stripe.com" in create_checkout_link.func("item-1", 35)
    metadata = fake_stripe.v1.payment_links.create.call_args.kwargs["params"]["metadata"]
    redis_client.setex("negotiated_price:buyer-1:item-1", 60, "31.50")

    session = _paid_session(metadata, 3500, old_link)
    result = webhooks.handle_checkout_completed({"data": {"object": session}})
    assert result["status"] == "stale_checkout"
    fake_stripe.v1.refunds.create.assert_called_once()
    orders.update.assert_called_once_with({"status": "refunded"})
    claim.assert_not_called()
    transactions.insert.assert_not_called()
    send.assert_not_awaited()

    fake_stripe.v1.payment_links.create.return_value = MagicMock(id="plink_2", url="https://buy.stripe.com/new")
    result = create_checkout_link.func("item-1", 31.5, messages=[HumanMessage("I accept RM31.50")])
    assert "https://buy.stripe.com/new" in result
    fake_stripe.v1.payment_links.update.assert_called_once_with("plink_1", params={"active": False})


async def test_public_buy_now_is_5000_sen(purchase, client, auth_user, fake_stripe):
    auth_user("buyer-2")
    response = await client.post("/payment/checkout", json={"item_id": "item-1"})
    assert response.status_code == 200
    params = fake_stripe.v1.checkout.sessions.create.call_args.kwargs["params"]
    assert params["line_items"][0]["price_data"]["unit_amount"] == 5000


async def test_confirmation_endpoint_refunds_a_superseded_buy_now_session(purchase, client, auth_user, fake_stripe):
    _, _, transactions, claim, send = purchase
    auth_user("buyer-1")
    assert (await client.post("/payment/checkout", json={"item_id": "item-1"})).status_code == 200
    metadata = fake_stripe.v1.checkout.sessions.create.call_args.kwargs["params"]["metadata"]
    redis_client.setex("negotiated_price:buyer-1:item-1", 60, "35.00")
    fake_stripe.v1.checkout.sessions.retrieve.return_value = _paid_session(metadata, 5000)

    response = await client.post("/payment/confirm-payment?session_id=cs_test_old")
    assert response.status_code == 200
    assert response.json()["status"] == "refunded"
    fake_stripe.v1.refunds.create.assert_called_once()
    claim.assert_not_called()
    transactions.insert.assert_not_called()
    send.assert_not_awaited()


def test_unpersisted_payment_link_is_deactivated(purchase, fake_stripe, monkeypatch):
    monkeypatch.setattr("domains.billing.payment_state.store_pending_payment", lambda **_kw: False)
    result = create_checkout_link.func("item-1", 50, messages=[HumanMessage("I accept RM50.00")])
    assert result.startswith("Error saving payment link")
    assert "https://" not in result
    fake_stripe.v1.payment_links.update.assert_called_once_with("plink_1", params={"active": False})


@pytest.mark.parametrize("cause", ["expired", "floor_changed", "new_quote"])
async def test_checkout_requires_confirmation_of_a_changed_price(purchase, client, auth_user, fake_stripe, cause):
    item, *_ = purchase
    auth_user("buyer-1")
    key = "negotiated_price:buyer-1:item-1"
    redis_client.setex(key, 60, "35.00")
    if cause == "expired":
        redis_client.delete(key)
    elif cause == "floor_changed":
        item["min_price"] = 40
    else:
        redis_client.setex(key, 60, "31.50")

    request = {"item_id": "item-1", "expected_amount_sen": 3500}
    stale = await client.post("/payment/checkout", json=request)
    assert stale.status_code == 409
    assert stale.json() == {"detail": {"code": "checkout_price_changed"}}
    fake_stripe.v1.checkout.sessions.create.assert_not_called()

    current = 3150 if cause == "new_quote" else 5000
    retry = await client.post("/payment/checkout", json={**request, "expected_amount_sen": current})
    assert retry.status_code == 200
    params = fake_stripe.v1.checkout.sessions.create.call_args.kwargs["params"]
    assert params["line_items"][0]["price_data"]["unit_amount"] == current


@pytest.fixture
def live_chat(purchase, client, turn_env, auth_user, monkeypatch):
    item, *_ = purchase
    item.update(id="e66bd2ed-5100-47b9-8472-f02ca2e43352", name="L'Occitane Hand Cream", price=75, min_price=64)
    ledger = turn_env("buyer-1")
    auth_user("buyer-1")
    memory = MagicMock()
    memory.add_message.side_effect = lambda uid, role, msg, *a, **k: ledger["persisted"].append((uid, role, msg))
    monkeypatch.setattr("domains.negotiation.bot.conversation_memory", memory)
    monkeypatch.setattr(BillingService, "verified_order_for_item", lambda *_: None)
    monkeypatch.setattr("domains.negotiation.bot.fetch_history", lambda *_: [])
    storefront_db = MagicMock()
    storefront_db.table.return_value.select.return_value.eq.return_value.is_.return_value.execute.return_value.data = [
        item
    ]
    monkeypatch.setattr("core.connector.user_supabase", storefront_db)
    monkeypatch.setattr(catalog_routes, "get_optional_user_id", AsyncMock(return_value="buyer-1"))

    async def say(message):
        response = await client.post(
            "/chat/stream", json={"item_id": item["id"], "message": message}, headers={"Authorization": "Bearer sample"}
        )
        assert response.status_code == 200
        frames = [json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: {")]
        assert not any(frame["type"] == "error" for frame in frames), response.text
        reply = "".join(frame["delta"] for frame in frames if frame["type"] == "text-delta")
        prices = [frame["data"]["discounted_price"] for frame in frames if frame["type"] == "data-discount"]
        return reply, prices

    return item, ledger, say


async def test_live_below_floor_conversation_and_duplicate_confirmation(live_chat, client, fake_stripe, purchase):
    item, ledger, say = live_chat
    _, orders, transactions, claim, _ = purchase
    for message in ("can make it 50", "how about 55", "i okay with 60", "yes", "可以給我60 塊嗎", "RM63.99"):
        reply, quotes = await say(message)
        assert reply
        assert quotes == []
        assert all(
            value not in reply for value in ("RM60", "RM64", "payment is confirmed", "shipping details", "https://")
        )
        assert ledger["persisted"][-1][2] == reply
    fake_stripe.v1.payment_links.create.assert_not_called()
    orders.insert.assert_not_called()
    assert (await client.get(f"/items/{item['id']}")).json().get("discounted_price") is None

    reply, quotes = await say("Boleh RM65?")
    assert "Saya menerima RM65.00" in reply
    assert quotes == [65]
    storefront = (await client.get(f"/items/{item['id']}")).json()
    assert storefront["price"] == 75 and storefront["discounted_price"] == 65
    reply, _ = await say("yes")
    assert "[Pay RM65.00](https://buy.stripe.com/test_link)" in reply
    assert "still pending" in reply
    assert (await say("yes"))[0] == reply
    fake_stripe.v1.payment_links.create.assert_called_once()
    assert fake_stripe.v1.prices.create.call_args.kwargs["params"]["unit_amount"] == 6500
    orders.insert.assert_not_called()

    response = await client.post(
        "/payment/checkout",
        json={"item_id": item["id"], "expected_amount_sen": round(storefront["discounted_price"] * 100)},
    )
    assert response.status_code == 200
    buy_now = fake_stripe.v1.checkout.sessions.create.call_args.kwargs["params"]
    assert buy_now["line_items"][0]["price_data"]["unit_amount"] == 6500

    metadata = fake_stripe.v1.payment_links.create.call_args.kwargs["params"]["metadata"]
    fake_stripe.v1.checkout.sessions.retrieve.return_value = _paid_session(metadata, 6500, "plink_1")
    payment = await client.post("/payment/confirm-payment?session_id=cs_test_1")
    assert payment.json()["status"] == "success"
    item.update(status="sold", buyer_id="buyer-1")
    claim.return_value = (False, item)
    orders.insert.return_value.execute.side_effect = RuntimeError("duplicate key value violates unique constraint")
    orders.select.return_value.eq.return_value.limit.return_value.execute.return_value.data = [
        {"id": "order-1", "status": "pending_info", "buyer_id": "buyer-1"}
    ]
    repeated = await client.post("/payment/confirm-payment?session_id=cs_test_1")
    assert repeated.json()["status"] == "already_sold"
    transactions.insert.assert_called_once()
    fake_stripe.v1.refunds.create.assert_not_called()


async def test_live_exact_floor_requires_three_rounds_in_chat(live_chat):
    _, _, say = live_chat
    for text in ("My final offer is RM64", "最后出价 RM64", "Tawaran terakhir saya RM64"):
        reply, quotes = await say(text)
        assert "RM64" not in reply
        assert all(price > 64 for price in quotes)
    reply, quotes = await say("可以給我64 塊嗎")
    assert "我接受 RM64.00" in reply
    assert quotes == [64]


async def test_chat_checkout_failure_can_retry_without_a_second_agreement(live_chat, fake_stripe):
    _, _, say = live_chat
    assert (await say("Can you do RM65?"))[1] == [65]
    fake_stripe.v1.payment_links.create.side_effect = RuntimeError("provider unavailable")
    failed, _ = await say("yes")
    assert "couldn’t create the checkout link" in failed
    assert "Buy Now" not in failed and "https://" not in failed and "shipping details" not in failed
    fake_stripe.v1.payment_links.create.side_effect = None
    retried, _ = await say("generate the payment link")
    assert "[Pay RM65.00](https://buy.stripe.com/test_link)" in retried


async def test_model_text_cannot_stream_invented_payment_or_prices(live_chat, monkeypatch):
    _, ledger, say = live_chat

    class FakeAgent:
        async def astream(self, *_args, **_kwargs):
            for piece in ("Thanks for your pay", "ment! Please send shipping details. I can do R", "M60."):
                yield AIMessageChunk(content=piece), {}

    @asynccontextmanager
    async def provider():
        yield MagicMock(as_metadata=lambda: {"provider": "test"})

    monkeypatch.setattr("domains.negotiation.bot._get_customer_agent", lambda: FakeAgent())
    monkeypatch.setattr("domains.negotiation.bot.llm_session", provider)
    monkeypatch.setattr("domains.negotiation.bot.get_item_details_for_context", lambda *_: None)
    reply, quotes = await say("Does the 150 g tube come sealed?")
    assert "Thanks" not in reply and "shipping details" not in reply and "RM60" not in reply
    assert quotes == []
    assert ledger["persisted"][-1][2] == reply


async def test_shipping_status_requires_a_verified_payment_and_shipment(live_chat, monkeypatch, purchase):
    item, _, say = live_chat
    _, orders, transactions, _, _ = purchase
    from domains.billing.services import BillingService as Service

    # The order row alone is insufficient. Payment fulfillment can create it before claiming the item.
    orders.select.return_value.eq.return_value.eq.return_value.in_.return_value.execute.return_value.data = [
        {"id": "order-1", "stripe_payment_id": "pi_test", "status": "confirmed"}
    ]
    completed = (
        transactions.select.return_value.eq.return_value.eq.return_value.eq.return_value.limit.return_value.execute
    )
    completed.return_value.data = []
    admin = MagicMock()
    admin.table.side_effect = {"orders": orders, "transactions": transactions}.__getitem__
    monkeypatch.setattr("domains.billing.services.admin_supabase", admin)
    monkeypatch.setattr(Service, "verified_order_for_item", _verified_order_for_item)

    assert "haven’t verified" in (await say("Has my order shipped?"))[0]
    completed.return_value.data = [{"stripe_payment_id": "pi_test"}]
    assert "has not shipped yet" in (await say("Has my order shipped?"))[0]
    orders.select.return_value.eq.return_value.eq.return_value.in_.return_value.execute.return_value.data[0][
        "status"
    ] = "shipped"
    assert (await say("Has my order shipped?"))[0] == "Your order has shipped."
    assert item["id"] in {call.args[1] for call in orders.select.return_value.eq.return_value.eq.call_args_list}


_verified_order_for_item = staticmethod(BillingService.verified_order_for_item)
