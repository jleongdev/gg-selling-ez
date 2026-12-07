"""
Tests for the buyer auth routes — SPEC-093.

These routes are the whole point of the migration: every Supabase call the SPA
used to make now happens here, and the browser gets a cookie instead of a token.
So the assertions are mostly about what is NOT in the response.

`new_user_client` is bound at import time in auth_routes, so it is patched there.
"""

import time
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

import domains.identity.auth_routes as auth_routes
from core.cache import redis_client
from core.env import USER_COOKIE_NAME
from domains.identity.user_session import _SESS_KEY, create_session


def make_session(user_id="user-1", access="access-1", refresh="refresh-1"):
    return SimpleNamespace(
        access_token=access,
        refresh_token=refresh,
        expires_at=int(time.time()) + 3600,
        user=SimpleNamespace(id=user_id, email="buyer@example.com", user_metadata={"name": "Buyer"}),
    )


@pytest.fixture
def fake_auth(monkeypatch):
    """Stand in for the throwaway anon client auth_routes builds per call."""
    client = MagicMock()
    monkeypatch.setattr(auth_routes, "new_user_client", lambda: client)
    return client


# ---------------------------------------------------------------------------
# Login
# ---------------------------------------------------------------------------


async def test_login_sets_an_httponly_cookie_and_returns_no_token(client, fake_auth):
    fake_auth.auth.sign_in_with_password.return_value = SimpleNamespace(session=make_session())

    res = await client.post("/auth/login", json={"email": "Buyer@Example.com ", "password": "hunter2"})

    assert res.status_code == 200
    body = res.json()
    assert body["user"]["id"] == "user-1"
    assert "access_token" not in str(body)
    assert "refresh-1" not in str(body)

    set_cookie = res.headers.get_list("set-cookie")
    session_cookie = next(c for c in set_cookie if c.startswith(f"{USER_COOKIE_NAME}="))
    assert "HttpOnly" in session_cookie
    assert "access-1" not in session_cookie

    # The address is normalised before it reaches Supabase.
    fake_auth.auth.sign_in_with_password.assert_called_once()
    assert fake_auth.auth.sign_in_with_password.call_args[0][0]["email"] == "buyer@example.com"


async def test_login_with_bad_credentials_is_401_and_says_nothing_useful(client, fake_auth):
    fake_auth.auth.sign_in_with_password.side_effect = Exception("Invalid login credentials")

    res = await client.post("/auth/login", json={"email": "b@example.com", "password": "wrong"})

    assert res.status_code == 401
    assert res.json()["detail"] == "Invalid email or password"
    assert not [c for c in res.headers.get_list("set-cookie") if c.startswith(f"{USER_COOKIE_NAME}=")]


async def test_login_rejects_a_response_with_no_session(client, fake_auth):
    fake_auth.auth.sign_in_with_password.return_value = SimpleNamespace(session=None)

    res = await client.post("/auth/login", json={"email": "b@example.com", "password": "x"})
    assert res.status_code == 401


async def test_login_is_throttled_per_address_and_ip_before_supabase_sees_it(client, fake_auth):
    """SEC-14: Turnstile alone is not a limit on guesses against one account."""
    fake_auth.auth.sign_in_with_password.side_effect = Exception("Invalid login credentials")
    body = {"email": "victim@example.com", "password": "guess"}

    for _ in range(auth_routes._LOGIN_MAX):
        assert (await client.post("/auth/login", json=body)).status_code == 401

    res = await client.post("/auth/login", json={**body, "email": " Victim@Example.com"})
    assert res.status_code == 429
    assert fake_auth.auth.sign_in_with_password.call_count == auth_routes._LOGIN_MAX


async def test_the_login_limit_is_per_account(client, fake_auth):
    fake_auth.auth.sign_in_with_password.side_effect = Exception("Invalid login credentials")
    for _ in range(auth_routes._LOGIN_MAX):
        await client.post("/auth/login", json={"email": "a@example.com", "password": "x"})

    fake_auth.auth.sign_in_with_password.side_effect = None
    fake_auth.auth.sign_in_with_password.return_value = SimpleNamespace(session=make_session())
    res = await client.post("/auth/login", json={"email": "b@example.com", "password": "right"})
    assert res.status_code == 200


def test_the_account_ceiling_is_above_the_per_ip_ceiling():
    """The owner on one address hits the per-IP limit first and never spends the account's."""
    assert auth_routes._LOGIN_ACCOUNT_MAX > auth_routes._LOGIN_MAX


# ---------------------------------------------------------------------------
# Register
# ---------------------------------------------------------------------------


async def test_register_opens_no_session_even_when_supabase_returns_one(client, fake_auth):
    """Confirmation is the emailed link's job. Exactly one route mints a cookie."""
    fake_auth.auth.sign_up.return_value = SimpleNamespace(session=make_session())

    res = await client.post("/auth/register", json={"email": "new@example.com", "password": "hunter2"})

    assert res.status_code == 200
    assert res.json() == {"confirmation_sent": True}
    assert not [c for c in res.headers.get_list("set-cookie") if c.startswith(f"{USER_COOKIE_NAME}=")]


async def test_register_does_not_disclose_an_existing_account(client, fake_auth):
    fake_auth.auth.sign_up.side_effect = Exception("User already registered")

    res = await client.post("/auth/register", json={"email": "taken@example.com", "password": "hunter2"})

    assert res.status_code == 200
    assert res.json() == {"confirmation_sent": True}


async def test_register_points_the_confirmation_link_at_the_api_callback(client, fake_auth):
    fake_auth.auth.sign_up.return_value = SimpleNamespace(session=None)

    await client.post("/auth/register", json={"email": "new@example.com", "password": "hunter2"})

    options = fake_auth.auth.sign_up.call_args[0][0]["options"]
    assert options["email_redirect_to"].endswith("/auth/callback")


# ---------------------------------------------------------------------------
# Session / logout
# ---------------------------------------------------------------------------


async def test_session_is_401_without_a_cookie(client):
    res = await client.get("/auth/session")
    assert res.status_code == 401


async def test_session_returns_the_user_behind_the_cookie(client, fake_auth):
    sid = create_session("user-7", "access-1", "refresh-1", int(time.time()) + 3600)
    fake_auth.auth.get_user.return_value = SimpleNamespace(
        user=SimpleNamespace(id="user-7", email="b@example.com", user_metadata={})
    )

    res = await client.get("/auth/session", cookies={USER_COOKIE_NAME: sid})

    assert res.status_code == 200
    assert res.json()["user"]["id"] == "user-7"
    # A fresh CSRF token rides along, for a browser that dropped the cookie.
    assert [c for c in res.headers.get_list("set-cookie") if c.startswith("nl_csrf=")]


async def test_session_is_401_once_the_key_is_deleted(client, fake_auth):
    """Instant revocation — the property the opaque id exists for."""
    sid = create_session("user-7", "access-1", "refresh-1", int(time.time()) + 3600)
    redis_client.delete(f"{_SESS_KEY}{sid}")

    res = await client.get("/auth/session", cookies={USER_COOKIE_NAME: sid})
    assert res.status_code == 401


async def test_logout_revokes_the_session_server_side(client):
    sid = create_session("user-7", "access-1", "refresh-1", int(time.time()) + 3600)
    csrf = redis_client.get(f"ucsrf:{sid}") or _mint_csrf(sid)

    res = await client.post("/auth/logout", cookies={USER_COOKIE_NAME: sid}, headers={"X-CSRF-Token": csrf})

    assert res.status_code == 200
    assert redis_client.get(f"{_SESS_KEY}{sid}") is None


def _mint_csrf(sid: str) -> str:
    from core.csrf import USER_SCOPE, generate_csrf_token

    return generate_csrf_token(sid, USER_SCOPE)


# ---------------------------------------------------------------------------
# OAuth
# ---------------------------------------------------------------------------


async def test_oauth_start_redirects_to_supabase_with_a_challenge_and_stashes_the_verifier(client):
    res = await client.get("/auth/oauth/start?provider=google", follow_redirects=False)

    assert res.status_code == 302
    location = res.headers["location"]
    assert "/auth/v1/authorize" in location
    assert "provider=google" in location
    assert "code_challenge=" in location
    assert "code_challenge_method=s256" in location

    pkce = next(c for c in res.headers.get_list("set-cookie") if c.startswith("nl_pkce="))
    assert "HttpOnly" in pkce
    # The verifier itself must not be the challenge that just went on the wire.
    assert "code_challenge" not in pkce


async def test_oauth_start_rejects_an_unknown_provider(client):
    res = await client.get("/auth/oauth/start?provider=evilcorp", follow_redirects=False)
    assert res.status_code == 400


async def test_oauth_start_refuses_an_offsite_next(client):
    res = await client.get("/auth/oauth/start?next=https://evil.example", follow_redirects=False)
    assert res.status_code == 302
    pkce = next(c for c in res.headers.get_list("set-cookie") if c.startswith("nl_pkce="))
    assert "evil.example" not in pkce


async def test_callback_without_a_verifier_sets_no_session(client, fake_auth):
    """A code that did not start here is not redeemable. That is PKCE. GoTrue
    only issues one after verifying an emailed link, so the visitor is told the
    address is confirmed and asked to sign in — without a session."""
    res = await client.get("/auth/callback?code=stolen-code", follow_redirects=False)

    assert res.status_code == 302
    assert res.headers["location"].endswith("/confirm?status=confirmed")
    assert not [c for c in res.headers.get_list("set-cookie") if c.startswith(f"{USER_COOKIE_NAME}=")]
    fake_auth.auth.exchange_code_for_session.assert_not_called()


async def test_callback_exchanges_a_code_and_lands_in_the_spa(client, fake_auth):
    fake_auth.auth.exchange_code_for_session.return_value = SimpleNamespace(session=make_session("user-9"))

    start = await client.get("/auth/oauth/start?next=/orders", follow_redirects=False)
    pkce_value = _cookie_value(start, "nl_pkce")

    res = await client.get(
        "/auth/callback?code=good-code",
        cookies={"nl_pkce": pkce_value},
        follow_redirects=False,
    )

    assert res.status_code == 302
    assert res.headers["location"].endswith("/orders")
    session_cookie = next(c for c in res.headers.get_list("set-cookie") if c.startswith(f"{USER_COOKIE_NAME}="))
    assert "HttpOnly" in session_cookie
    assert "access-1" not in session_cookie


async def test_dev_callback_preserves_session_on_the_resolved_storefront_origin(client, fake_auth, monkeypatch):
    frontend = "http://localhost:3001"
    backend = "http://localhost:8000"
    monkeypatch.setattr(auth_routes, "FRONTEND_URL", frontend)
    fake_auth.auth.exchange_code_for_session.return_value = SimpleNamespace(session=make_session("user-9"))
    fake_auth.auth.get_user.return_value = SimpleNamespace(user=make_session("user-9").user)

    listing_path = "/items/test-item"
    await client.get(f"{backend}/auth/oauth/start", params={"next": listing_path}, follow_redirects=False)
    callback = await client.get(f"{backend}/auth/callback?code=good-code", follow_redirects=False)
    assert callback.headers["location"] == f"{frontend}{listing_path}"

    session = await client.get(f"{backend}/auth/session", headers={"Origin": frontend})
    assert session.json()["user"]["id"] == "user-9"
    assert session.headers["access-control-allow-origin"] == frontend
    assert (await client.get("http://127.0.0.1:8000/auth/session")).status_code == 401

    missing_csrf = await client.post(f"{backend}/auth/logout", headers={"Origin": frontend})
    assert missing_csrf.status_code == 403
    csrf = client.cookies.get("nl_csrf")
    logout = await client.post(f"{backend}/auth/logout", headers={"Origin": frontend, "X-CSRF-Token": csrf})
    assert logout.status_code == 200


async def test_callback_verifies_an_email_token_hash(client, fake_auth):
    fake_auth.auth.verify_otp.return_value = SimpleNamespace(session=make_session("user-3"))

    res = await client.get(
        "/auth/callback?token_hash=abc&type=signup",
        cookies={"nl_signup": _signup_cookie(None, "buyer@example.com")},
        follow_redirects=False,
    )

    assert res.status_code == 302
    assert res.headers["location"].endswith("/confirm?status=confirmed&signed_in=1")
    assert [c for c in res.headers.get_list("set-cookie") if c.startswith(f"{USER_COOKIE_NAME}=")]
    fake_auth.auth.verify_otp.assert_called_once_with({"token_hash": "abc", "type": "signup"})


async def test_a_recovery_link_lands_on_the_reset_form(client, fake_auth):
    fake_auth.auth.verify_otp.return_value = SimpleNamespace(session=make_session("user-3"))

    res = await client.get("/auth/callback?token_hash=abc&type=recovery", follow_redirects=False)

    assert res.headers["location"].endswith("/reset-password")


async def test_an_expired_link_lands_on_login_with_no_session(client, fake_auth):
    fake_auth.auth.verify_otp.side_effect = Exception("Token has expired")

    res = await client.get("/auth/callback?token_hash=stale&type=signup", follow_redirects=False)

    assert "/login?error=link_invalid" in res.headers["location"]
    assert not [c for c in res.headers.get_list("set-cookie") if c.startswith(f"{USER_COOKIE_NAME}=")]


def _cookie_value(response, name: str) -> str:
    raw = next(c for c in response.headers.get_list("set-cookie") if c.startswith(f"{name}="))
    return raw.split(";")[0].split("=", 1)[1]


# ---------------------------------------------------------------------------
# Password recovery
# ---------------------------------------------------------------------------


@pytest.fixture
def recovery_mail(monkeypatch):
    """The admin client that mints the recovery token, and our mailer."""
    admin = MagicMock()
    admin.auth.admin.generate_link.return_value = SimpleNamespace(properties=SimpleNamespace(hashed_token="hashed-abc"))
    monkeypatch.setattr(auth_routes, "admin_supabase", admin)
    sent: list[tuple[str, str]] = []

    def fake_send(to_email, url):
        sent.append((to_email, url))
        return True

    monkeypatch.setattr("core.email_service.send_password_reset_email", fake_send)
    return SimpleNamespace(admin=admin, sent=sent)


async def test_forgot_password_always_reports_sent(client, fake_auth, recovery_mail):
    recovery_mail.admin.auth.admin.generate_link.side_effect = Exception("User not found")

    res = await client.post("/auth/password/forgot", json={"email": "ghost@example.com"})

    assert res.status_code == 200
    assert res.json() == {"sent": True}
    assert recovery_mail.sent == []
    fake_auth.auth.reset_password_email.assert_not_called()


async def test_forgot_password_emails_a_token_hash_link(client, fake_auth, recovery_mail):
    res = await client.post("/auth/password/forgot", json={"email": "Buyer@Example.com"})

    assert res.json() == {"sent": True}
    [(to, url)] = recovery_mail.sent
    assert to == "buyer@example.com"
    assert url.endswith("/auth/callback?token_hash=hashed-abc&type=recovery")
    fake_auth.auth.reset_password_email.assert_not_called()


async def test_forgot_password_falls_back_to_supabase_mailer(client, fake_auth, recovery_mail, monkeypatch):
    monkeypatch.setattr("core.email_service.send_password_reset_email", lambda *_: False)

    res = await client.post("/auth/password/forgot", json={"email": "buyer@example.com"})

    assert res.json() == {"sent": True}
    fake_auth.auth.reset_password_email.assert_called_once()


async def test_recovery_link_opens_a_recovery_session_on_the_reset_page(client, fake_auth):
    fake_auth.auth.verify_otp.return_value = SimpleNamespace(session=make_session())

    res = await client.get("/auth/callback", params={"token_hash": "hashed-abc", "type": "recovery"})

    assert res.status_code == 302
    assert res.headers["location"].endswith("/reset-password")
    assert any(c.startswith("nl_sid=") for c in res.headers.get_list("set-cookie"))


async def test_reset_password_requires_the_recovery_session(client, fake_auth, auth_user):
    auth_user("user-1")
    res = await client.post("/auth/password/reset", json={"new_password": "a-new-password"})
    assert res.status_code == 401


async def test_reset_password_updates_through_the_recovery_session(client, fake_auth, auth_user):
    auth_user("user-1")
    sid = create_session("user-1", "access-1", "refresh-1", int(time.time()) + 3600, is_recovery=True)

    res = await client.post(
        "/auth/password/reset",
        json={"new_password": "a-new-password"},
        cookies={USER_COOKIE_NAME: sid},
        headers={"X-CSRF-Token": _mint_csrf(sid)},
    )

    assert res.status_code == 200
    fake_auth.auth.set_session.assert_called_once_with("access-1", "refresh-1")
    fake_auth.auth.update_user.assert_called_once_with({"password": "a-new-password"})


async def test_reset_password_signs_out_every_other_session(client, fake_auth, auth_user):
    """SEC-10: whoever held the old password is signed out, not left on a 30-day session."""
    auth_user("user-1")
    expires = int(time.time()) + 3600
    attacker = create_session("user-1", "access-0", "refresh-0", expires)
    sid = create_session("user-1", "access-1", "refresh-1", expires, is_recovery=True)

    res = await client.post(
        "/auth/password/reset",
        json={"new_password": "a-new-password"},
        cookies={USER_COOKIE_NAME: sid},
        headers={"X-CSRF-Token": _mint_csrf(sid)},
    )

    assert res.status_code == 200
    assert redis_client.get(f"{_SESS_KEY}{attacker}") is None
    assert redis_client.get(f"{_SESS_KEY}{sid}") is not None


async def test_a_failed_reset_signs_nobody_out(client, fake_auth, auth_user):
    auth_user("user-1")
    expires = int(time.time()) + 3600
    other = create_session("user-1", "access-0", "refresh-0", expires)
    sid = create_session("user-1", "access-1", "refresh-1", expires, is_recovery=True)
    fake_auth.auth.update_user.side_effect = Exception("weak password")

    res = await client.post(
        "/auth/password/reset",
        json={"new_password": "a-new-password"},
        cookies={USER_COOKIE_NAME: sid},
        headers={"X-CSRF-Token": _mint_csrf(sid)},
    )

    assert res.status_code == 400
    assert redis_client.get(f"{_SESS_KEY}{other}") is not None


async def test_reset_password_rejects_a_short_password(client, fake_auth, auth_user):
    auth_user("user-1")
    sid = create_session("user-1", "access-1", "refresh-1", int(time.time()) + 3600, is_recovery=True)

    res = await client.post(
        "/auth/password/reset",
        json={"new_password": "short"},
        cookies={USER_COOKIE_NAME: sid},
        headers={"X-CSRF-Token": _mint_csrf(sid)},
    )

    assert res.status_code == 400
    fake_auth.auth.update_user.assert_not_called()


async def test_a_signup_link_lands_on_the_confirmation_screen(client, fake_auth):
    """An email link starts in the inbox, not in this browser, so there is no
    `next` to return to — without an explicit landing the visitor would be
    dropped on the homepage with no sign that anything happened."""
    fake_auth.auth.verify_otp.return_value = SimpleNamespace(session=make_session("user-3"))

    res = await client.get("/auth/callback?token_hash=abc&type=signup", follow_redirects=False)

    assert res.headers["location"].endswith("/confirm?status=confirmed")


async def test_an_email_change_link_lands_on_the_profile(client, fake_auth):
    fake_auth.auth.verify_otp.return_value = SimpleNamespace(session=make_session("user-3"))

    res = await client.get("/auth/callback?token_hash=abc&type=email_change", follow_redirects=False)

    assert res.headers["location"].endswith("/profile?status=email_updated")


# ---------------------------------------------------------------------------
# SPEC-108: an uploaded avatar is stored as a key and served as a CDN URL
# ---------------------------------------------------------------------------


def test_user_payload_serves_an_uploaded_avatar_from_the_cdn():
    legacy = "https://test-project.supabase.co/storage/v1/object/public/test-images/avatars/u-1/old.png?"
    user = SimpleNamespace(
        id="u-1",
        email="b@example.com",
        user_metadata={"custom_avatar_url": "avatars/u-1/abc.png", "avatar_url": legacy, "name": "B"},
    )

    payload = auth_routes._user_payload(user)

    assert payload["user_metadata"] == {
        "custom_avatar_url": "https://cdn.example.test/avatars/u-1/abc.png",
        "avatar_url": "https://cdn.example.test/avatars/u-1/old.png",
        "name": "B",
    }
    # The user object itself is not mutated.
    assert user.user_metadata["custom_avatar_url"] == "avatars/u-1/abc.png"


def test_user_payload_passes_a_provider_photo_through():
    google = "https://lh3.googleusercontent.com/a/photo"
    user = SimpleNamespace(id="u-1", email="b@example.com", user_metadata={"avatar_url": google})

    assert auth_routes._user_payload(user)["user_metadata"] == {"avatar_url": google}


# ---------------------------------------------------------------------------
# Sign-up confirmation: only the registering browser is signed in
# ---------------------------------------------------------------------------


def _signup_cookie(verifier, email) -> str:
    """The value as Starlette's set_cookie writes it (RFC 6265 quoted)."""
    import json
    from http.cookies import _quote

    return _quote(json.dumps({"v": verifier, "e": email}))


def _has_session(res) -> bool:
    return any(c.startswith(f"{USER_COOKIE_NAME}=") for c in res.headers.get_list("set-cookie"))


async def test_register_remembers_the_browser_with_the_pkce_verifier(client, fake_auth):
    fake_auth.auth.sign_up.return_value = SimpleNamespace(session=None)
    fake_auth.auth._storage_key = "sb-test-auth-token"
    fake_auth.auth._storage.get_item.return_value = "verifier-123"

    res = await client.post("/auth/register", json={"email": "New@Example.com", "password": "hunter2"})

    raw = next(c for c in res.headers.get_list("set-cookie") if c.startswith("nl_signup="))
    assert "HttpOnly" in raw
    assert "verifier-123" in raw and "new@example.com" in raw
    fake_auth.auth._storage.get_item.assert_called_once_with("sb-test-auth-token-code-verifier")


async def test_a_confirmation_code_in_the_registering_browser_signs_in(client, fake_auth):
    fake_auth.auth.exchange_code_for_session.return_value = SimpleNamespace(session=make_session("user-5"))

    res = await client.get(
        "/auth/callback?code=confirm-code",
        cookies={"nl_signup": _signup_cookie("verifier-123", "buyer@example.com")},
        follow_redirects=False,
    )

    assert res.headers["location"].endswith("/confirm?status=confirmed&signed_in=1")
    assert _has_session(res)
    assert fake_auth.auth.exchange_code_for_session.call_args[0][0]["code_verifier"] == "verifier-123"
    cleared = next(c for c in res.headers.get_list("set-cookie") if c.startswith("nl_signup="))
    assert "Max-Age=0" in cleared or "expires=" in cleared.lower()


async def test_a_token_hash_confirmed_in_another_browser_opens_no_session(client, fake_auth):
    fake_auth.auth.verify_otp.return_value = SimpleNamespace(session=make_session("user-3"))

    res = await client.get("/auth/callback?token_hash=abc&type=signup", follow_redirects=False)

    assert res.headers["location"].endswith("/confirm?status=confirmed")
    assert not _has_session(res)


async def test_a_signup_cookie_for_another_address_opens_no_session(client, fake_auth):
    fake_auth.auth.verify_otp.return_value = SimpleNamespace(session=make_session("user-3"))

    res = await client.get(
        "/auth/callback?token_hash=abc&type=signup",
        cookies={"nl_signup": _signup_cookie(None, "someone-else@example.com")},
        follow_redirects=False,
    )

    assert res.headers["location"].endswith("/confirm?status=confirmed")
    assert not _has_session(res)


async def test_a_rejected_confirmation_code_lands_on_login(client, fake_auth):
    fake_auth.auth.exchange_code_for_session.side_effect = Exception("invalid flow state")

    res = await client.get(
        "/auth/callback?code=used-code",
        cookies={"nl_signup": _signup_cookie("verifier-123", "buyer@example.com")},
        follow_redirects=False,
    )

    assert "/login?error=link_invalid" in res.headers["location"]
    assert not _has_session(res)
