"""SPEC-089: email change links minted by the admin API and sent by our mailer."""

from types import SimpleNamespace
from unittest.mock import MagicMock
from urllib.parse import parse_qs, urlsplit

import pytest

import domains.identity.auth_routes as auth_routes
from domains.identity import email_change


def _props(hashed="hash", otp="123456"):
    return SimpleNamespace(properties=SimpleNamespace(hashed_token=hashed, email_otp=otp))


@pytest.fixture
def admin(monkeypatch):
    fake = MagicMock()
    fake.auth.admin.generate_link.side_effect = lambda params: (
        _props("hash-new", "111111") if params["type"] == "email_change_new" else _props("hash-current", "222222")
    )
    monkeypatch.setattr(email_change, "admin_supabase", fake)
    return fake


@pytest.fixture
def mailer(monkeypatch):
    sent: list[dict] = []

    def fake_send(to_email, url, *, new_email, to_new_address):
        sent.append({"to": to_email, "url": url, "new_email": new_email, "to_new": to_new_address})
        return True

    monkeypatch.setattr("core.email_service.send_email_change_confirmation", fake_send)
    return sent


def _link_id(url: str) -> str:
    query = parse_qs(urlsplit(url).query)
    assert query["type"] == ["email_change"]
    return query["change"][0]


def test_both_addresses_get_a_link_with_no_address_or_code_in_it(admin, mailer):
    assert email_change.send_email_change_links("old@example.com", "new@example.com") is True

    by_to = {m["to"]: m for m in mailer}
    assert set(by_to) == {"old@example.com", "new@example.com"}
    assert by_to["new@example.com"]["to_new"] is True
    for message in mailer:
        assert "example.com" not in message["url"]
        assert "111111" not in message["url"] and "hash-current" not in message["url"]


def test_new_address_redeems_with_the_otp_and_current_with_the_hash(admin, mailer):
    email_change.send_email_change_links("old@example.com", "new@example.com")
    by_to = {m["to"]: _link_id(m["url"]) for m in mailer}

    assert email_change.redeem_email_change_link(by_to["new@example.com"]) == {
        "email": "new@example.com",
        "token": "111111",
        "type": "email_change",
    }
    assert email_change.redeem_email_change_link(by_to["old@example.com"]) == {
        "token_hash": "hash-current",
        "type": "email_change",
    }


def test_a_link_works_once(admin, mailer):
    email_change.send_email_change_links("old@example.com", "new@example.com")
    link_id = _link_id(mailer[0]["url"])
    assert email_change.redeem_email_change_link(link_id) is not None
    assert email_change.redeem_email_change_link(link_id) is None


def test_generation_failure_reports_false_so_supabase_can_take_over(admin, mailer):
    admin.auth.admin.generate_link.side_effect = Exception("boom")
    assert email_change.send_email_change_links("old@example.com", "new@example.com") is False
    assert mailer == []


@pytest.fixture
def callback_client(monkeypatch):
    fake = MagicMock()
    monkeypatch.setattr(auth_routes, "new_user_client", lambda: fake)
    return fake


async def test_first_confirmation_lands_on_the_profile_pending_notice(client, callback_client, admin, mailer):
    email_change.send_email_change_links("old@example.com", "new@example.com")
    callback_client.auth.verify_otp.return_value = SimpleNamespace(session=None, user=None)

    res = await client.get("/auth/callback", params={"type": "email_change", "change": _link_id(mailer[0]["url"])})

    assert res.status_code == 302
    assert res.headers["location"].endswith("/profile?status=email_change_pending")


async def test_second_confirmation_lands_on_email_updated(client, callback_client, admin, mailer):
    from tests.test_auth_routes import make_session

    email_change.send_email_change_links("old@example.com", "new@example.com")
    callback_client.auth.verify_otp.return_value = SimpleNamespace(session=make_session())

    res = await client.get("/auth/callback", params={"type": "email_change", "change": _link_id(mailer[1]["url"])})

    assert res.headers["location"].endswith("/profile?status=email_updated")


async def test_unknown_link_id_is_rejected(client, callback_client):
    res = await client.get("/auth/callback", params={"type": "email_change", "change": "nope"})
    assert res.headers["location"].endswith("/login?error=link_invalid")
    callback_client.auth.verify_otp.assert_not_called()
