"""SPEC-090: CF-Connecting-IP is trusted only from a Cloudflare peer."""

from types import SimpleNamespace

import pytest

from core.ip import get_client_ip, is_cloudflare_ip

CF_EDGE = "172.68.10.5"  # inside 172.64.0.0/13


def _req(headers, host):
    return SimpleNamespace(headers=headers, client=SimpleNamespace(host=host) if host else None)


def test_cf_header_is_trusted_from_a_cloudflare_peer():
    assert get_client_ip(_req({"CF-Connecting-IP": "198.51.100.42"}, CF_EDGE)) == "198.51.100.42"


def test_lowercase_cf_header_is_trusted_from_a_cloudflare_peer():
    assert get_client_ip(_req({"cf-connecting-ip": "198.51.100.43"}, CF_EDGE)) == "198.51.100.43"


def test_spoofed_cf_header_from_a_non_cloudflare_peer_is_ignored():
    """A caller hitting *.vercel.app directly must not choose its own IP."""
    assert get_client_ip(_req({"CF-Connecting-IP": "1.2.3.4"}, "203.0.113.10")) == "203.0.113.10"


def test_x_forwarded_for_is_never_read():
    assert get_client_ip(_req({"X-Forwarded-For": "attacker.spoofed.ip"}, "203.0.113.10")) == "203.0.113.10"


def test_unknown_client():
    assert get_client_ip(_req({}, None)) == "unknown"


def test_on_vercel_the_peer_is_x_real_ip(monkeypatch):
    monkeypatch.setenv("VERCEL", "1")
    # Direct to the vercel.app alias: x-real-ip is the caller; its CF header is ignored.
    assert get_client_ip(_req({"x-real-ip": "203.0.113.7", "cf-connecting-ip": "9.9.9.9"}, "10.0.0.1")) == "203.0.113.7"
    # Through Cloudflare: x-real-ip is the edge, so the CF header names the client.
    assert get_client_ip(_req({"x-real-ip": CF_EDGE, "cf-connecting-ip": "198.51.100.9"}, "10.0.0.1")) == "198.51.100.9"


def test_off_vercel_x_real_ip_is_ignored(monkeypatch):
    monkeypatch.delenv("VERCEL", raising=False)
    assert get_client_ip(_req({"x-real-ip": "6.6.6.6"}, "203.0.113.10")) == "203.0.113.10"


def test_asgi_scope_with_cloudflare_peer():
    scope = {"type": "http", "headers": [(b"cf-connecting-ip", b"203.0.113.88")], "client": (CF_EDGE, 54321)}
    assert get_client_ip(scope) == "203.0.113.88"


def test_asgi_scope_spoof_ignored():
    scope = {"type": "http", "headers": [(b"cf-connecting-ip", b"203.0.113.88")], "client": ("198.51.100.99", 1)}
    assert get_client_ip(scope) == "198.51.100.99"


def test_asgi_scope_unknown():
    assert get_client_ip({"type": "http", "headers": []}) == "unknown"


@pytest.mark.parametrize(
    ("value", "expected"),
    [("173.245.48.1", True), ("2606:4700::1", True), ("8.8.8.8", False), ("not-an-ip", False)],
)
def test_is_cloudflare_ip(value, expected):
    assert is_cloudflare_ip(value) is expected
