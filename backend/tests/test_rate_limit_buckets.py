"""SPEC-090: which per-IP bucket each path lands in."""

import pytest

from core.limiter import resolve_route_limit


@pytest.mark.parametrize(
    ("path", "bucket"),
    [
        ("/auth/session", "session"),
        ("/auth/callback", "session"),
        ("/auth/oauth/start", "session"),
        ("/auth/login", "auth"),
        ("/auth/password/forgot", "auth"),
        ("/admin/auth/login", "admin_auth"),
        ("/chat/stream", "chat_stream"),
        ("/chat/notifications/stream", "notifications"),
        ("/chat/typing", "chat"),
        ("/payment/checkout", "checkout"),
        ("/payment/webhook/stripe", "webhook"),
        ("/webhooks/telegram", "webhook"),
        ("/user/abc/profile", "user"),
        ("/items", "items"),
        ("/somewhere-else", "default"),
    ],
)
def test_bucket_for_path(path, bucket):
    assert resolve_route_limit(path)[0] == bucket


def test_page_loads_do_not_spend_the_login_budget():
    """/auth/session runs on every page load; it must not share login's tight bucket."""
    assert resolve_route_limit("/auth/session")[0] != resolve_route_limit("/auth/login")[0]
