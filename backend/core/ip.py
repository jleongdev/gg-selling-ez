"""
Client IP resolution for gg-selling-ez (SPEC-090).

Production runs on Vercel, with Cloudflare proxying `api.gg-selling-ez.app`.
The raw `*.vercel.app` aliases answer too, without Cloudflare in front.

Trust model:
1. The peer is the address that connected to us. On Vercel (`VERCEL=1`) it is
   `x-real-ip`, which Vercel overwrites on every request, so a caller cannot
   forge it. Elsewhere (local dev, tests) it is the socket address.
2. `CF-Connecting-IP` names the real client only when the peer is a Cloudflare
   edge. A caller that reaches a `*.vercel.app` alias directly can send any
   `CF-Connecting-IP` it likes; trusting it would let one machine pose as
   unlimited IPs and skip every per-IP rate limit.

`X-Forwarded-For` is never read: anyone can prepend to it.
"""

from __future__ import annotations

import ipaddress
import os
from functools import lru_cache
from typing import Any

# https://www.cloudflare.com/ips/ (stable for years; update if Cloudflare adds a range).
_CLOUDFLARE_RANGES = (
    "173.245.48.0/20",
    "103.21.244.0/22",
    "103.22.200.0/22",
    "103.31.4.0/22",
    "141.101.64.0/18",
    "108.162.192.0/18",
    "190.93.240.0/20",
    "188.114.96.0/20",
    "197.234.240.0/22",
    "198.41.128.0/17",
    "162.158.0.0/15",
    "104.16.0.0/13",
    "104.24.0.0/14",
    "172.64.0.0/13",
    "131.0.72.0/22",
    "2400:cb00::/32",
    "2606:4700::/32",
    "2803:f800::/32",
    "2405:b500::/32",
    "2405:8100::/32",
    "2a06:98c0::/29",
    "2c0f:f248::/32",
)
_CLOUDFLARE_NETWORKS = tuple(ipaddress.ip_network(r) for r in _CLOUDFLARE_RANGES)


def _on_vercel() -> bool:
    return os.getenv("VERCEL") == "1"


@lru_cache(maxsize=4096)
def is_cloudflare_ip(value: str) -> bool:
    try:
        address = ipaddress.ip_address(value.strip())
    except ValueError:
        return False
    return any(address in network for network in _CLOUDFLARE_NETWORKS)


def _headers_from(scope_or_request: Any) -> dict[str, str]:
    if hasattr(scope_or_request, "headers"):
        return {str(k).lower(): str(v) for k, v in dict(scope_or_request.headers).items()}
    if isinstance(scope_or_request, dict):
        headers: dict[str, str] = {}
        for k, v in scope_or_request.get("headers", []):
            name = k.decode("latin-1") if isinstance(k, bytes) else str(k)
            headers[name.lower()] = v.decode("latin-1") if isinstance(v, bytes) else str(v)
        return headers
    return {}


def _socket_peer(scope_or_request: Any) -> str | None:
    if hasattr(scope_or_request, "headers"):
        client = getattr(scope_or_request, "client", None)
        host = getattr(client, "host", None) if client else None
        return host or None
    if isinstance(scope_or_request, dict):
        client = scope_or_request.get("client")
        if client and isinstance(client, (tuple, list)) and client[0]:
            return str(client[0])
    return None


def get_client_ip(scope_or_request: Any) -> str:
    """The client IP for rate limiting and audit, from a Request or ASGI scope."""
    headers = _headers_from(scope_or_request)
    peer = (headers.get("x-real-ip") or "").strip() if _on_vercel() else None
    peer = peer or _socket_peer(scope_or_request)

    cf_ip = (headers.get("cf-connecting-ip") or "").strip()
    if cf_ip and peer and is_cloudflare_ip(peer):
        return cf_ip
    return peer or "unknown"
