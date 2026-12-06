"""SPEC-086: the seller marks an order shipped from Telegram; the buyer gets an
email and a chat message with the tracking link."""

import json
from unittest.mock import AsyncMock, MagicMock

import pytest

from core import cache
from domains.billing import shipments
from domains.webhooks.telegram_listing import _parse_shipment

SECRET = "test-webhook-secret"
HEADER = "X-Telegram-Bot-Api-Secret-Token"
SELLER = 8801
ORDER = {
    "id": "ord-1",
    "item_id": "item-1",
    "item_name": "Squier Hello Kitty Electric Guitar",
    "buyer_id": "buyer-1",
    "amount": 1975.0,
    "status": "confirmed",
    "recipient_name": "Terry",
    "phone": "016-509 8986",
    "address": "8, Temiang Jaya 4, 31650 Ipoh, Perak",
    "courier": None,
    "tracking_number": None,
}


# --- Parsing ------------------------------------------------------------------


@pytest.mark.parametrize(
    "text,expected",
    [
        ("J&T 630123456789", ("J&T Express", "630123456789")),
        ("pos laju ER123456789MY", ("Pos Laju", "ER123456789MY")),
        ("630123456789 ninja van", ("Ninja Van", "630123456789")),
        ("Tracking: J&T, 630123456789.", ("J&T Express", "630123456789")),
    ],
)
def test_parses_courier_and_tracking(text, expected):
    assert _parse_shipment(text) == expected


@pytest.mark.parametrize("text", ["J&T", "630123456789", "shipped already", ""])
def test_rejects_incomplete_shipment_text(text):
    assert _parse_shipment(text) is None


# --- Billing ------------------------------------------------------------------


def _client(order):
    client = MagicMock()
    q = client.table.return_value
    q.select.return_value.eq.return_value.limit.return_value.execute.return_value.data = [order] if order else []
    q.update.return_value.eq.return_value.execute.side_effect = lambda: MagicMock(
        data=[{**order, **q.update.call_args[0][0]}]
    )
    return client


@pytest.fixture
def notify(monkeypatch):
    mock = MagicMock(return_value={"email": True, "chat": True})
    monkeypatch.setattr(shipments, "_notify_buyer", mock)
    return mock


def test_record_shipment_saves_tracking_and_notifies(notify):
    client = _client(ORDER)

    result = shipments.record_shipment("ord-1", ["item-1"], "jnt", "630123456789", supabase_client=client)

    update = client.table.return_value.update.call_args[0][0]
    assert update["status"] == "shipped" and update["courier"] == "J&T Express"
    assert update["tracking_number"] == "630123456789"
    assert update["tracking_url"] == "https://www.jtexpress.my/tracking?billcode=630123456789"
    assert result["ok"] and result["email"] and result["chat"]
    notify.assert_called_once()


def test_cannot_ship_another_sellers_order(notify):
    result = shipments.record_shipment("ord-1", ["other-item"], "J&T", "630123456789", supabase_client=_client(ORDER))
    assert result == {"ok": False, "error": "not_found"}
    notify.assert_not_called()


def test_cannot_ship_before_the_buyer_gives_an_address(notify):
    client = _client({**ORDER, "status": "pending_info"})
    result = shipments.record_shipment("ord-1", ["item-1"], "J&T", "630123456789", supabase_client=client)
    assert result["error"] == "not_ready"
    notify.assert_not_called()


def test_the_same_tracking_twice_notifies_once(notify):
    shipped = {**ORDER, "status": "shipped", "courier": "J&T Express", "tracking_number": "630123456789"}
    result = shipments.record_shipment("ord-1", ["item-1"], "J&T", "630123456789", supabase_client=_client(shipped))
    assert result["repeat"] is True
    notify.assert_not_called()


def test_buyer_gets_email_and_chat_with_the_link(monkeypatch):
    sent = {}
    monkeypatch.setattr("domains.billing.buyer.account_email", lambda uid: "buyer@example.com")
    monkeypatch.setattr(
        "core.email_service.send_shipment_notice",
        lambda email, facts, delivered=False: sent.update(email=email, facts=facts, delivered=delivered) or True,
    )
    emitted = []
    monkeypatch.setattr("core.bus.emit", lambda event, **p: emitted.append((event, p)) or 1)
    broadcast = MagicMock()
    monkeypatch.setattr("core.broadcast.broadcast_to_chat", broadcast)
    order = {
        **ORDER,
        "courier": "J&T Express",
        "tracking_number": "630123456789",
        "tracking_url": "https://www.jtexpress.my/tracking?billcode=630123456789",
    }

    result = shipments._notify_buyer(order)

    assert result == {"email": True, "chat": True}
    assert sent["email"] == "buyer@example.com" and sent["delivered"] is False
    assert sent["facts"]["tracking_url"].startswith("https://www.jtexpress.my/")
    event, payload = emitted[0]
    assert event == "shipment.recorded" and "jtexpress.my" in payload["message"]
    assert "jtexpress.my" in broadcast.call_args[0][1]


# --- Telegram flow --------------------------------------------------------------


@pytest.fixture(autouse=True)
def _secrets(monkeypatch):
    monkeypatch.setattr("domains.webhooks.routes.TELEGRAM_WEBHOOK_SECRET", SECRET, raising=False)


@pytest.fixture
def bot(monkeypatch):
    send = AsyncMock(return_value={"message_id": 1})
    monkeypatch.setattr("domains.webhooks.telegram_bot.send_message", send)
    catalog = MagicMock()
    catalog.list_items_by_seller.return_value = [{"id": "item-1", "name": "Guitar", "status": "sold"}]
    monkeypatch.setattr("domains.webhooks.telegram_bot.CatalogService", catalog)
    sellers = MagicMock()
    sellers.get_telegram_seller.return_value = {
        "telegram_id": SELLER,
        "created_at": "2026-12-01T00:00:00Z",
        "updated_at": "2026-12-01T01:00:00Z",
    }
    monkeypatch.setattr("domains.webhooks.telegram_bot.SellerService", sellers)
    billing = MagicMock()
    billing.list_orders_for_items.return_value = [ORDER]
    billing.record_shipment.return_value = {
        "ok": True,
        "repeat": False,
        "email": True,
        "chat": True,
        "order": {**ORDER, "tracking_url": "https://www.jtexpress.my/tracking?billcode=630123456789"},
    }
    monkeypatch.setattr("domains.billing.BillingService", billing)
    cache.redis_client.setex(f"tg:state:{SELLER}", 1800, json.dumps({"step": "menu", "telegram_id": SELLER}))
    return send, billing


def _texts(send):
    return " ".join(str(c.args) for c in send.await_args_list)


async def _update(client, update_id, **body):
    return await client.post(
        "/webhooks/telegram",
        content=json.dumps({"update_id": update_id, **body}),
        headers={HEADER: SECRET},
    )


async def _tap(client, update_id, data):
    cb = {"id": f"c{update_id}", "data": data, "message": {"chat": {"id": SELLER}}, "from": {"id": SELLER}}
    return await _update(client, update_id, callback_query=cb)


async def _say(client, update_id, text):
    msg = {"chat": {"id": SELLER, "type": "private"}, "from": {"id": SELLER}, "text": text}
    return await _update(client, update_id, message=msg)


async def test_seller_marks_an_order_shipped_from_telegram(client, bot):
    send, billing = bot

    await _tap(client, 91001, "menu:ship")
    assert "Which order did you ship?" in _texts(send) and "Squier Hello Kitty" in _texts(send)

    await _say(client, 91002, "1")
    assert "Terry" in _texts(send) and "31650 Ipoh" in _texts(send)

    await _say(client, 91003, "J&T 630123456789")
    assert "Courier: J&T Express" in _texts(send) and "Tracking: 630123456789" in _texts(send)

    await _tap(client, 91004, "mgmt:confirm_ship")
    billing.record_shipment.assert_called_once_with("ord-1", ["item-1"], "J&T Express", "630123456789")
    last = str(send.await_args_list[-1].args)
    assert "Marked" in last and "an email and a chat message" in last and "jtexpress.my" in last


async def test_no_orders_ready_says_so(client, bot):
    send, billing = bot
    billing.list_orders_for_items.return_value = [{**ORDER, "status": "pending_info"}]

    await _tap(client, 91101, "menu:ship")

    assert "No orders are ready to ship yet" in _texts(send)
    assert "waiting for the buyer's delivery details" in _texts(send)


def test_menu_offers_mark_as_shipped_when_there_are_listings():
    from domains.webhooks.telegram_bot import _menu_markup

    assert "menu:ship" in json.dumps(_menu_markup(1))
    assert "menu:ship" not in json.dumps(_menu_markup(0))
