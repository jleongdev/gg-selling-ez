"""Telegram Bot API client (SPEC-081).

Thin async wrapper over api.telegram.org. All calls use httpx2 (SPEC-080).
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
    parse_mode: str | None = None,
    disable_web_page_preview: bool = False,
) -> dict:
    """Send a text message. Optionally attach inline keyboard markup, and
    `parse_mode="HTML"` for links."""
    if not TELEGRAM_BOT_TOKEN:
        raise TelegramClientError("TELEGRAM_BOT_TOKEN is not set")
    payload: dict = {"chat_id": chat_id, "text": text}
    if parse_mode:
        payload["parse_mode"] = parse_mode
    if disable_web_page_preview:
        payload["link_preview_options"] = {"is_disabled": True}
    if reply_markup is not None:
        payload["reply_markup"] = reply_markup
    async with httpx2.AsyncClient(timeout=_TIMEOUT) as client:
        res = await client.post(f"{_API_BASE}/bot{TELEGRAM_BOT_TOKEN}/sendMessage", json=payload)
    body = res.json() if res.content else {}
    if not body.get("ok"):
        logger.error("Telegram sendMessage failed: %s", body.get("description"))
        raise TelegramClientError(body.get("description", "sendMessage failed"))
    return body.get("result", {})


async def edit_message_text(
    chat_id: int,
    message_id: int,
    text: str,
    reply_markup: dict | None = None,
) -> None:
    """Replace the text of a message the bot sent. "message is not modified"
    (same text) counts as success."""
    if not TELEGRAM_BOT_TOKEN:
        raise TelegramClientError("TELEGRAM_BOT_TOKEN is not set")
    payload: dict = {"chat_id": chat_id, "message_id": message_id, "text": text}
    if reply_markup is not None:
        payload["reply_markup"] = reply_markup
    async with httpx2.AsyncClient(timeout=_TIMEOUT) as client:
        res = await client.post(f"{_API_BASE}/bot{TELEGRAM_BOT_TOKEN}/editMessageText", json=payload)
    body = res.json() if res.content else {}
    if not body.get("ok") and "not modified" not in (body.get("description") or ""):
        logger.error("Telegram editMessageText failed: %s", body.get("description"))
        raise TelegramClientError(body.get("description", "editMessageText failed"))


async def get_file_download_path(file_id: str) -> str:
    """Resolve a Telegram file_id to a downloadable file_path (Bot API
    getFile). The token travels in the URL path; never log request URLs."""
    if not TELEGRAM_BOT_TOKEN:
        raise TelegramClientError("TELEGRAM_BOT_TOKEN is not set")
    async with httpx2.AsyncClient(timeout=_TIMEOUT) as client:
        res = await client.get(f"{_API_BASE}/bot{TELEGRAM_BOT_TOKEN}/getFile", params={"file_id": file_id})
    body = res.json() if res.content else {}
    if not body.get("ok"):
        logger.error("Telegram getFile failed: %s", body.get("description"))
        raise TelegramClientError(body.get("description", "getFile failed"))
    file_path = (body.get("result") or {}).get("file_path")
    if not file_path:
        raise TelegramClientError("getFile returned no file_path")
    return file_path


async def download_file(file_path: str) -> bytes:
    """Download file content from the Telegram file API."""
    if not TELEGRAM_BOT_TOKEN:
        raise TelegramClientError("TELEGRAM_BOT_TOKEN is not set")
    async with httpx2.AsyncClient(timeout=30.0) as client:
        res = await client.get(f"{_API_BASE}/file/bot{TELEGRAM_BOT_TOKEN}/{file_path}")
    if res.status_code != 200:
        logger.error("Telegram file download failed: HTTP %s", res.status_code)
        raise TelegramClientError(f"file download failed: HTTP {res.status_code}")
    return res.content


async def send_chat_action(chat_id: int, action: str = "typing") -> None:
    """Best-effort typing indicator; failures never abort processing."""
    if not TELEGRAM_BOT_TOKEN:
        return
    try:
        async with httpx2.AsyncClient(timeout=_TIMEOUT) as client:
            await client.post(
                f"{_API_BASE}/bot{TELEGRAM_BOT_TOKEN}/sendChatAction",
                json={"chat_id": chat_id, "action": action},
            )
    except Exception:
        logger.warning("sendChatAction failed for chat %s", chat_id)
