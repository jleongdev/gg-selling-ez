"""Inbound webhooks router (Telegram Bot & external integrations)."""

import hmac
import logging

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from core.env import TELEGRAM_WEBHOOK_SECRET

router = APIRouter(prefix="/webhooks", tags=["Webhooks"])

logger = logging.getLogger(__name__)

_SECRET_HEADER = "x-telegram-bot-api-secret-token"  # noqa: S105 — header name, not a credential


def _verify_secret(header_value: str | None) -> bool:
    """Fail closed: unset server secret or missing/mismatched header rejects."""
    if not TELEGRAM_WEBHOOK_SECRET or not header_value:
        return False
    return hmac.compare_digest(header_value.encode("utf-8"), TELEGRAM_WEBHOOK_SECRET.encode("utf-8"))


@router.post("/telegram")
async def telegram_webhook(request: Request) -> JSONResponse:
    """Receive Telegram updates.

    Returns 200 only after the update is fully processed (no untracked
    background work — Vercel serverless freezes the function after the
    response). Returns 500 on processing failure so Telegram retries, and 400
    on any secret mismatch.
    """
    if not _verify_secret(request.headers.get(_SECRET_HEADER)):
        logger.warning("Telegram webhook rejected: bad secret")
        return JSONResponse(status_code=400, content={"ok": False, "error": "bad secret"})

    update = await request.json()

    from domains.webhooks.telegram_bot import process_update

    try:
        # Dedup and side effects complete before this returns (SPEC-081).
        await process_update(update)
    except Exception:
        logger.exception("Telegram update processing failed")
        return JSONResponse(status_code=500, content={"ok": False, "error": "processing failed"})
    return JSONResponse(status_code=200, content={"ok": True})
