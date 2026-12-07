"""SPEC-085: buyers save delivery details once; the agent confirms them after payment."""

from unittest.mock import MagicMock

import pytest

from domains.billing import fulfillment
from domains.identity.services import IdentityService
from domains.negotiation import context
from domains.negotiation.tools.payment import get_saved_shipping_details

SAVED = {
    "recipient_name": "Aisyah Rahman",
    "phone": "012-345 6789",
    "shipping_address": "12 Jalan Bukit Bintang, 55100 Kuala Lumpur",
    "onboarded_at": "2026-12-07T00:00:00Z",
}


# --- Routes -------------------------------------------------------------------


async def test_get_returns_the_saved_details(client, auth_user, monkeypatch):
    auth_user("user-1")
    monkeypatch.setattr(IdentityService, "get_shipping_profile", staticmethod(lambda uid, **_: SAVED))

    res = await client.get("/user/user-1/shipping-profile")

    assert res.status_code == 200
    assert res.json() == {
        "recipient_name": "Aisyah Rahman",
        "phone": "012-345 6789",
        "shipping_address": "12 Jalan Bukit Bintang, 55100 Kuala Lumpur",
        "onboarded": True,
    }


async def test_get_with_no_row_is_empty_and_not_onboarded(client, auth_user, monkeypatch):
    auth_user("user-1")
    monkeypatch.setattr(IdentityService, "get_shipping_profile", staticmethod(lambda uid, **_: None))

    res = await client.get("/user/user-1/shipping-profile")

    assert res.json()["onboarded"] is False


async def test_cannot_read_another_users_details(client, auth_user):
    auth_user("user-1")
    res = await client.get("/user/user-2/shipping-profile")
    assert res.status_code == 403


async def test_put_saves_trimmed_fields_only(client, auth_user, monkeypatch):
    auth_user("user-1")
    save = MagicMock(return_value=SAVED)
    monkeypatch.setattr(IdentityService, "save_shipping_profile", staticmethod(save))

    res = await client.put(
        "/user/user-1/shipping-profile",
        json={"recipient_name": "  Aisyah Rahman ", "phone": "", "shipping_address": " 12 Jalan Bukit Bintang "},
    )

    assert res.status_code == 200
    save.assert_called_once_with(
        "user-1", {"recipient_name": "Aisyah Rahman", "shipping_address": "12 Jalan Bukit Bintang"}
    )


async def test_put_skip_writes_no_fields(client, auth_user, monkeypatch):
    auth_user("user-1")
    save = MagicMock(return_value={"onboarded_at": "now"})
    monkeypatch.setattr(IdentityService, "save_shipping_profile", staticmethod(save))

    res = await client.put("/user/user-1/shipping-profile", json={"skip": True, "phone": "0123456789"})

    assert res.json()["onboarded"] is True
    save.assert_called_once_with("user-1", {})


async def test_put_rejects_a_bad_phone(client, auth_user, monkeypatch):
    auth_user("user-1")
    monkeypatch.setattr(IdentityService, "save_shipping_profile", staticmethod(MagicMock()))

    res = await client.put("/user/user-1/shipping-profile", json={"phone": "call me maybe"})

    assert res.status_code == 400


def test_save_upserts_only_shipping_columns_and_marks_onboarded():
    client = MagicMock()
    client.table.return_value.select.return_value.eq.return_value.limit.return_value.execute.return_value.data = [SAVED]

    IdentityService.save_shipping_profile("user-1", {"phone": "0123", "is_banned": True}, supabase_client=client)

    row = client.table.return_value.upsert.call_args[0][0]
    assert row["id"] == "user-1" and row["phone"] == "0123" and row["onboarded_at"]
    assert "is_banned" not in row


# --- Agent tool ---------------------------------------------------------------


def test_tool_returns_saved_details_for_confirmation(monkeypatch):
    monkeypatch.setattr(IdentityService, "get_shipping_profile", staticmethod(lambda uid, **_: SAVED))
    context.set_context(user_id="user-1")

    out = get_saved_shipping_details.func()

    assert "SAVED DETAILS" in out and "Aisyah Rahman" in out and "Kuala Lumpur" in out
    assert "Missing" not in out


def test_tool_lists_missing_fields(monkeypatch):
    partial = {"recipient_name": "Aisyah Rahman", "phone": None, "shipping_address": None}
    monkeypatch.setattr(IdentityService, "get_shipping_profile", staticmethod(lambda uid, **_: partial))
    context.set_context(user_id="user-1")

    out = get_saved_shipping_details.func()

    assert "Missing: phone, address" in out


def test_tool_with_nothing_saved_says_ask(monkeypatch):
    monkeypatch.setattr(IdentityService, "get_shipping_profile", staticmethod(lambda uid, **_: None))
    context.set_context(user_id="user-1")

    assert get_saved_shipping_details.func().startswith("NO SAVED DETAILS")


def test_tool_fails_closed_without_a_user():
    context.set_context(user_id=None)
    assert get_saved_shipping_details.func().startswith("ERROR")


# --- Post-payment message -----------------------------------------------------


def test_payment_message_asks_to_confirm_saved_details(monkeypatch):
    monkeypatch.setattr(IdentityService, "get_shipping_profile", staticmethod(lambda uid, **_: SAVED))

    msg = fulfillment._shipping_prompt("user-1", "Desk Lamp", 75)

    assert "Aisyah Rahman" in msg and 'Reply "yes"' in msg
    assert "1. Full Name" not in msg


def test_payment_message_asks_for_details_when_none_saved(monkeypatch):
    monkeypatch.setattr(IdentityService, "get_shipping_profile", staticmethod(lambda uid, **_: None))

    msg = fulfillment._shipping_prompt("user-1", "Desk Lamp", 75)

    assert "1. Full Name" in msg


# --- Seller notification --------------------------------------------------------


def test_complete_shipping_emits_order_shipping_confirmed(monkeypatch):
    from domains.billing import BillingService
    from domains.negotiation.tools.payment import collect_shipping_info

    current = {
        "recipient_name": None,
        "phone": None,
        "address": None,
        "item_id": "item-1",
        "item_name": "Desk Lamp",
        "amount": 75,
    }
    monkeypatch.setattr(BillingService, "get_order_shipping_for_buyer", staticmethod(lambda *a, **k: current))
    monkeypatch.setattr(BillingService, "update_order_shipping_for_buyer", staticmethod(lambda *a, **k: True))
    emitted = []
    monkeypatch.setattr("core.bus.emit", lambda event, **payload: emitted.append((event, payload)) or 1)
    context.set_context(user_id="user-1")

    collect_shipping_info.func(order_id="ord-1", recipient_name="Aisyah", phone="0123456789", address="KL")

    assert emitted and emitted[0][0] == "order.shipping_confirmed"
    payload = emitted[0][1]
    assert payload["item_id"] == "item-1" and payload["address"] == "KL" and payload["recipient_name"] == "Aisyah"


def test_partial_shipping_emits_nothing(monkeypatch):
    from domains.billing import BillingService
    from domains.negotiation.tools.payment import collect_shipping_info

    current = {"recipient_name": None, "phone": None, "address": None, "item_id": "item-1"}
    monkeypatch.setattr(BillingService, "get_order_shipping_for_buyer", staticmethod(lambda *a, **k: current))
    monkeypatch.setattr(BillingService, "update_order_shipping_for_buyer", staticmethod(lambda *a, **k: True))
    emitted = []
    monkeypatch.setattr("core.bus.emit", lambda event, **payload: emitted.append(event) or 1)
    context.set_context(user_id="user-1")

    collect_shipping_info.func(order_id="ord-1", recipient_name="Aisyah")

    assert emitted == []


# --- "yes" is saved by the server, not left to the model ---------------------------

from domains.negotiation import shipping_confirm  # noqa: E402


def test_plain_affirmatives_in_three_languages():
    for text in ("yes", "Yes!", "ok", "yes please", "betul", "boleh", "好的", "是的", "可以"):
        assert shipping_confirm.is_plain_affirmative(text), text
    for text in ("no", "yes but change the address", "tak", "不是", "1900", "", "can you do 1900?"):
        assert not shipping_confirm.is_plain_affirmative(text), text


def _orders(monkeypatch, orders):
    from domains.billing import BillingService

    monkeypatch.setattr(BillingService, "list_orders_for_buyer", staticmethod(lambda uid, **_: orders))


def test_yes_saves_profile_details_to_the_pending_order(monkeypatch):
    _orders(monkeypatch, [{"id": "ord-9", "item_id": "item-1", "item_name": "Guitar", "status": "pending_info"}])
    monkeypatch.setattr(IdentityService, "get_shipping_profile", staticmethod(lambda uid, **_: SAVED))
    calls = []

    class FakeTool:
        @staticmethod
        def func(**kwargs):
            calls.append(kwargs)
            return "Shipping information saved! ..."

    monkeypatch.setattr("domains.negotiation.tools.payment.collect_shipping_info", FakeTool)

    note = shipping_confirm.apply_saved_shipping_on_yes("user-1", "item-1", "yes")

    assert calls == [
        {
            "order_id": "ord-9",
            "recipient_name": "Aisyah Rahman",
            "phone": "012-345 6789",
            "address": "12 Jalan Bukit Bintang, 55100 Kuala Lumpur",
        }
    ]
    assert note and "ALREADY saved" in note


def test_yes_without_a_pending_order_does_nothing(monkeypatch):
    _orders(monkeypatch, [{"id": "ord-9", "item_id": "item-1", "status": "confirmed"}])
    monkeypatch.setattr(IdentityService, "get_shipping_profile", staticmethod(lambda uid, **_: SAVED))

    assert shipping_confirm.apply_saved_shipping_on_yes("user-1", "item-1", "yes") is None


def test_yes_without_complete_saved_details_does_nothing(monkeypatch):
    _orders(monkeypatch, [{"id": "ord-9", "item_id": "item-1", "status": "pending_info"}])
    monkeypatch.setattr(
        IdentityService, "get_shipping_profile", staticmethod(lambda uid, **_: {**SAVED, "phone": None})
    )
    monkeypatch.setattr(shipping_confirm, "extract_shipping_from_chat", lambda *_: None)

    assert shipping_confirm.apply_saved_shipping_on_yes("user-1", "item-1", "yes") is None


def test_seller_is_not_notified_without_all_details(monkeypatch):
    from unittest.mock import AsyncMock

    from domains.webhooks import payment_notify as pn

    send = AsyncMock()
    monkeypatch.setattr("domains.webhooks.telegram_client.send_message", send)
    pn._on_shipping_confirmed(order_id="o", item_id="i", recipient_name=None, phone=None, address=None)
    send.assert_not_awaited()


# --- SPEC-091: details typed in the chat --------------------------------------

BUYER_CHAT = [
    "Lim Excelyynx",
    "0123456788",
    "Regina Residence Usj 1, Regina, Jalan Subang Permai",
    "Yup confirm",
]


def test_yes_saves_details_the_buyer_typed_in_chat(monkeypatch):
    """Prod: the buyer typed name, phone and address, confirmed twice, and the
    model said "Your order is all set" without saving anything."""
    _orders(
        monkeypatch,
        [{"id": "ord-7", "item_id": "item-1", "status": "pending_info", "created_at": "2026-12-07T12:25:20Z"}],
    )
    monkeypatch.setattr(IdentityService, "get_shipping_profile", staticmethod(lambda uid, **_: {}))
    monkeypatch.setattr(shipping_confirm, "_buyer_messages_since", lambda uid, since: BUYER_CHAT)

    class FakeModel:
        def invoke(self, _messages):
            from types import SimpleNamespace

            return SimpleNamespace(
                content='{"recipient_name": "Lim Excelyynx", "phone": "0123456788", '
                '"address": "Regina Residence Usj 1, Regina, Jalan Subang Permai"}'
            )

    monkeypatch.setattr("domains.negotiation.llm_factory.get_chat_model", lambda **_: FakeModel())
    calls = []

    class FakeTool:
        @staticmethod
        def func(**kwargs):
            calls.append(kwargs)
            return "Shipping information saved! ..."

    monkeypatch.setattr("domains.negotiation.tools.payment.collect_shipping_info", FakeTool)

    note = shipping_confirm.apply_saved_shipping_on_yes("user-1", "item-1", "Yup confirm")

    assert calls == [
        {
            "order_id": "ord-7",
            "recipient_name": "Lim Excelyynx",
            "phone": "0123456788",
            "address": "Regina Residence Usj 1, Regina, Jalan Subang Permai",
        }
    ]
    assert note and "ALREADY saved" in note


@pytest.mark.parametrize(
    "raw",
    [
        {"recipient_name": "Someone Else", "phone": "0123456788", "address": "Regina Residence Usj 1, Regina"},
        {"recipient_name": "Lim Excelyynx", "phone": "0199999999", "address": "Regina Residence Usj 1, Regina"},
        {"recipient_name": "Lim Excelyynx", "phone": "0123456788", "address": "1 Invented Road, Penang"},
        {"recipient_name": "Lim Excelyynx", "phone": "0123456788", "address": None},
        {"recipient_name": "Lim Excelyynx", "phone": "12345", "address": "Regina Residence Usj 1, Regina"},
    ],
)
def test_extracted_values_must_come_from_what_the_buyer_typed(raw):
    assert shipping_confirm._valid_details(raw, "\n".join(BUYER_CHAT)) is None


def test_extracted_values_that_match_the_chat_pass():
    raw = {
        "recipient_name": "Lim Excelyynx",
        "phone": "+60 12-345 6788",
        "address": "Regina Residence Usj 1, Regina, Jalan Subang Permai",
    }
    assert shipping_confirm._valid_details(raw, "\n".join(BUYER_CHAT)) is not None


def test_confirm_phrases_count_as_yes():
    for text in ("Yup confirm", "Yes confirm", "confirm", "ok", "betul", "确认"):
        assert shipping_confirm.is_plain_affirmative(text), text
