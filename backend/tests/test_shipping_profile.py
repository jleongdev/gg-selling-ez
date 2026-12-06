"""SPEC-085: buyers save delivery details once; the agent confirms them after payment."""

from unittest.mock import MagicMock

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
