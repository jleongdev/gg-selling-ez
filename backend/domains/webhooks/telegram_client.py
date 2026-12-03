"""Telegram Bot API client (SPEC-119).

Thin async wrapper over api.telegram.org. All calls use httpx2 (SPEC-118).
The bot token must never appear in logs; it only travels in the URL path,
which Telegram's API requires. Callers must not log request URLs.
"""

from __future__ import annotations

import logging

import httpx2

from core.env import TELEGRAM_BOT_TOKEN

logger = logging.getLogger(__name__)

_API_BASE = "https://api.telegram.org"
_TIMEOUT = 10.0


class TelegramClientError(RuntimeError):
    """Raised when the Telegram Bot API rejects or fails a call."""


async def send_message(
    chat_id: int,
    text: str,
    reply_markup: dict | None = None,
) -> dict:
    """Send a text message. Optionally attach inline keyboard markup."""
    if not TELEGRAM_BOT_TOKEN:
        raise TelegramClientError("TELEGRAM_BOT_TOKEN is not set")
    payload: dict = {"chat_id": chat_id, "text": text}
    if reply_markup is not None:
        payload["reply_markup"] = reply_markup
    async with httpx2.AsyncClient(timeout=_TIMEOUT) as client:
        res = await client.post(f"{_API_BASE}/bot{TELEGRAM_BOT_TOKEN}/sendMessage", json=payload)
    body = res.json() if res.content else {}
    if not body.get("ok"):
        logger.error("Telegram sendMessage failed: %s", body.get("description"))
        raise TelegramClientError(body.get("description", "sendMessage failed"))
    return body.get("result", {})
