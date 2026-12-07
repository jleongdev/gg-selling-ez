"""Email change links sent from our own mailer (SPEC-089).

Supabase's mailer failed this flow on prod in two ways:

1. Without custom SMTP, Supabase delivers only to the project team's own
   addresses. The current address (a team member) got its email; the new
   address got nothing, so the change never completed.
2. Its link returns `?code=` (PKCE), which the API cannot redeem.

So the API mints both confirmations through the admin API and sends them with
`core.email_service`. Secure email change needs both addresses to confirm:

- current address: GoTrue's `hashed_token` verifies (`type=email_change`);
- new address: its `hashed_token` does not verify, but its `email_otp` does,
  together with the new address.

Each link carries only a random id. The id maps in Redis to what verification
needs, so no address or code appears in a URL, and each id works once.
"""

from __future__ import annotations

import json
import secrets
from urllib.parse import urlencode

from core.cache import redis_client
from core.connector import admin_supabase
from core.env import API_BASE_URL
from core.logger import logger

# GoTrue's default email OTP lifetime is one hour.
LINK_TTL_SECONDS = 3600
_KEY = "email_change_link:{}"


def _store(payload: dict) -> str:
    link_id = secrets.token_urlsafe(24)
    redis_client.setex(_KEY.format(link_id), LINK_TTL_SECONDS, json.dumps(payload))
    return link_id


def _link(link_id: str) -> str:
    return f"{API_BASE_URL}/auth/callback?{urlencode({'type': 'email_change', 'change': link_id})}"


def send_email_change_links(current_email: str, new_email: str) -> bool:
    """Start the change and email both addresses. Returns False when our
    mailer could not send, so the caller can fall back to Supabase's mailer."""
    from core.email_service import send_email_change_confirmation

    try:
        new_props = admin_supabase.auth.admin.generate_link(
            {"type": "email_change_new", "email": current_email, "new_email": new_email}
        ).properties
    except Exception as e:  # noqa: BLE001
        logger.warning(f"Email change link not generated: {e}")
        return False

    current_link = None
    try:
        current_props = admin_supabase.auth.admin.generate_link(
            {"type": "email_change_current", "email": current_email, "new_email": new_email}
        ).properties
        if current_props.hashed_token:
            current_link = _link(_store({"token_hash": current_props.hashed_token}))
    except Exception as e:  # noqa: BLE001 — secure email change is off: one link is enough
        logger.info(f"No current-address confirmation needed: {e}")

    if not new_props.email_otp:
        return False
    new_link = _link(_store({"email": new_email, "token": new_props.email_otp}))

    sent_new = send_email_change_confirmation(new_email, new_link, new_email=new_email, to_new_address=True)
    sent_current = True
    if current_link:
        sent_current = send_email_change_confirmation(
            current_email, current_link, new_email=new_email, to_new_address=False
        )
    return sent_new and sent_current


def redeem_email_change_link(link_id: str) -> dict | None:
    """The verify_otp params for a link id, used once. None when unknown or expired."""
    key = _KEY.format(link_id)
    raw = redis_client.get(key)
    if not raw:
        return None
    redis_client.delete(key)
    try:
        stored = json.loads(raw)
    except (TypeError, ValueError):
        return None
    if stored.get("token_hash"):
        return {"token_hash": stored["token_hash"], "type": "email_change"}
    if stored.get("email") and stored.get("token"):
        return {"email": stored["email"], "token": stored["token"], "type": "email_change"}
    return None
