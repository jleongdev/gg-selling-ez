"""Inbound webhooks router (Telegram Bot & external integrations)."""

from fastapi import APIRouter

router = APIRouter(prefix="/webhooks", tags=["Webhooks"])
