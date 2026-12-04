"""Telegram seller bot logic (SPEC-081 — Day 1).

Pure update handling for onboarding and the main menu. Calls downward domains
only: `SellerService` (identity, level 0) and `CatalogService` (catalog,
level 1). No direct Supabase queries. Day 2 (listing flow) and Day 3 (item
CRUD, sale alerts) are placeholders that reply with a coming-soon message.

Onboarding completion contract: the seller row is the source of truth once
the Redis state expires. `updated_at != created_at` marks a completed
onboarding. The bot writes that marker through the existing
`SellerService.update_seller_contact(tid)` no-field update, which bumps
`updated_at` only. This covers the skip-both path.
"""

from __future__ import annotations

import logging
import re

from domains.catalog import CatalogService
from domains.identity import SellerService
from domains.webhooks.telegram_client import send_message
from domains.webhooks.telegram_state import (
    claim_update,
    get_state,
    mark_update_done,
    release_update,
    set_state,
)

logger = logging.getLogger(__name__)

# Phone rule: at least 7 actual digits; spaces, dashes and brackets are
# separators, not content.
_PHONE_RE = re.compile(r"^\+?[\d\s\-()]+$")
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

STEPS = ("phone", "email", "done")


def _keyboard(rows: list[list[str]]) -> dict:
    return {"inline_keyboard": [[{"text": label, "callback_data": data} for label, data in row] for row in rows]}


_SKIP_ROW = [[("Skip", "flow:skip")]]


def _menu_markup(item_count: int) -> dict:
    rows: list[list[tuple[str, str]]] = [[("Create Listing", "menu:create")]]
    if item_count > 0:
        rows.append([("Check Status", "menu:status")])
        rows.append([("Edit Listing", "menu:edit")])
        rows.append([("Delete Listing", "menu:delete")])
    return _keyboard(rows)


async def _send(chat_id: int, text: str, markup: dict | None = None) -> None:
    await send_message(chat_id, text, reply_markup=markup)


def _onboarding_complete(seller: dict | None) -> bool:
    """A seller row whose updated_at differs from created_at finished
    onboarding (the completion marker bumps updated_at only)."""
    if not seller:
        return False
    created = seller.get("created_at")
    updated = seller.get("updated_at")
    return bool(created and updated and updated != created)


def _phone_prompt() -> str:
    return "Optional: share your phone number so buyers can reach you about this sale. Tap Skip if you prefer not to."


def _email_prompt() -> str:
    return (
        "Optional: share your email address so we can alert you about a "
        "sale even if Telegram is unavailable. Tap Skip if you prefer not to."
    )


async def _show_menu(chat_id: int, telegram_id: int) -> None:
    items = CatalogService.list_items_by_seller(telegram_id)
    count = len(items)
    if count == 0:
        await _send(
            chat_id,
            "You have no listings yet. Create your first listing to start selling.",
            _menu_markup(0),
        )
    else:
        await _send(
            chat_id,
            f"You have {count} listing(s). What would you like to do?",
            _menu_markup(count),
        )


async def _handle_start(chat_id: int, telegram_id: int, username: str | None, display_name: str | None) -> None:
    state = await get_state(chat_id)
    seller = SellerService.get_telegram_seller(telegram_id)

    if state is None:
        if _onboarding_complete(seller):
            await _show_menu(chat_id, telegram_id)
            return
        # First contact or expired state with an incomplete seller: register
        # (upsert is idempotent) and start or resume onboarding.
        SellerService.upsert_telegram_seller(telegram_id, username=username, display_name=display_name)
        state = {"step": "phone", "phone": None, "email": None}
        await set_state(chat_id, state)
        await _send(chat_id, "Welcome to gg-selling-ez! Let me set you up as a seller.")
        await _send(chat_id, _phone_prompt(), _keyboard(_SKIP_ROW))
        return

    # Incomplete onboarding with live state: resume at the saved step.
    step = state.get("step", "phone")
    if step == "phone":
        await _send(chat_id, _phone_prompt(), _keyboard(_SKIP_ROW))
    elif step == "email":
        await _send(chat_id, _email_prompt(), _keyboard(_SKIP_ROW))
    else:
        await _show_menu(chat_id, telegram_id)


async def _complete_onboarding(chat_id: int, telegram_id: int, state: dict) -> None:
    # Persist collected contact fields through the identity service. A
    # no-field call bumps updated_at, marking onboarding complete even when
    # the seller skipped both fields.
    SellerService.update_seller_contact(
        telegram_id,
        phone=state.get("phone"),
        email=state.get("email"),
    )
    state["step"] = "done"
    await set_state(chat_id, state)
    await _show_menu(chat_id, telegram_id)


async def _handle_text(chat_id: int, telegram_id: int, text: str) -> None:
    state = await get_state(chat_id)
    if state is None or state.get("step") == "done":
        await _handle_start(chat_id, telegram_id, None, None)
        return

    step = state.get("step")
    if step == "phone":
        digits = sum(ch.isdigit() for ch in text)
        if not _PHONE_RE.match(text.strip()) or digits < 7:
            await _send(chat_id, "That does not look like a phone number. Try again, or tap Skip.")
            return
        state["phone"] = text.strip()
        state["step"] = "email"
        await set_state(chat_id, state)
        await _send(chat_id, _email_prompt(), _keyboard(_SKIP_ROW))
        return

    if step == "email":
        if not _EMAIL_RE.match(text.strip()):
            await _send(chat_id, "That does not look like an email address. Try again, or tap Skip.")
            return
        state["email"] = text.strip()
        await _complete_onboarding(chat_id, telegram_id, state)
        return


async def _handle_callback(chat_id: int, telegram_id: int, data: str) -> None:
    state = await get_state(chat_id) or {}
    if data == "flow:skip":
        step = state.get("step", "phone")
        if step == "phone":
            state["step"] = "email"
            state["phone"] = None
            await set_state(chat_id, state)
            await _send(chat_id, _email_prompt(), _keyboard(_SKIP_ROW))
        elif step == "email":
            state["email"] = None
            await _complete_onboarding(chat_id, telegram_id, state)
        return

    # Day 2 / Day 3 placeholders.
    if data == "menu:create":
        await _send(chat_id, "Photo listing is coming soon. Watch this space!")
    elif data in ("menu:status", "menu:edit", "menu:delete"):
        await _send(chat_id, "Listing management is coming soon. Watch this space!")


async def process_update(update: dict) -> None:
    """Process one Telegram update end to end. Raises on failure so the
    webhook route can return 500 and Telegram retries."""
    update_id = update.get("update_id")
    if update_id is None:
        return

    if not await claim_update(update_id):
        # A duplicate delivery of a completed or in-flight update.
        logger.info("Skipping duplicate telegram update %s", update_id)
        return

    try:
        message = update.get("message") or {}
        callback = update.get("callback_query") or {}
        chat = message.get("chat") or callback.get("message", {}).get("chat") or {}
        chat_id = chat.get("id")
        if chat_id is None:
            await mark_update_done(update_id)
            return
        from_user = message.get("from") or callback.get("from") or {}
        # Onboarding is 1:1. Ignore group/channel updates entirely (SPEC-081
        # review: in a group the state key would be shared and any member
        # could answer another seller's prompts).
        if chat.get("type") not in (None, "private"):
            await mark_update_done(update_id)
            return
        telegram_id = from_user.get("id") or chat_id

        text = message.get("text")
        if text and text.startswith("/start"):
            await _handle_start(
                chat_id,
                telegram_id,
                from_user.get("username"),
                from_user.get("first_name") or from_user.get("display_name"),
            )
        elif text:
            await _handle_text(chat_id, telegram_id, text)
        elif callback.get("data"):
            await _handle_callback(chat_id, telegram_id, callback["data"])

        await mark_update_done(update_id)
    except Exception:
        # Release the claim so Telegram's retry of this update is processed.
        await release_update(update_id)
        raise
