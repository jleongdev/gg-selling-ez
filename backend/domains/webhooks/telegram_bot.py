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

from core.cache import redis_client
from domains.catalog import CatalogService
from domains.identity import SellerService
from domains.webhooks.telegram_client import send_message
from domains.webhooks.telegram_state import (
    claim_update,
    conversation_turn,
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


def _skip_markup(language: str) -> dict:
    from domains.webhooks.telegram_listing import _t

    return _keyboard([[(_t(language, "skip"), "flow:skip")]])


def _menu_markup(item_count: int, language: str = "en") -> dict:
    from domains.webhooks.telegram_listing import _t

    actions = ["create"]
    if item_count:
        actions.extend(("status", "edit", "delete", "ship"))
    rows = [[(_t(language, f"menu_{action}"), f"menu:{action}")] for action in actions]
    rows.append([(_t(language, "change_language"), "menu:language")])
    return _keyboard(rows)


async def _send(
    chat_id: int,
    text: str,
    markup: dict | None = None,
    parse_mode: str | None = None,
    disable_web_page_preview: bool = False,
) -> int | None:
    """Send a message; returns its message_id when Telegram gives one."""
    result = await send_message(
        chat_id,
        text,
        reply_markup=markup,
        parse_mode=parse_mode,
        disable_web_page_preview=disable_web_page_preview,
    )
    message_id = result.get("message_id") if isinstance(result, dict) else None
    return message_id if isinstance(message_id, int) else None


def _onboarding_complete(seller: dict | None) -> bool:
    """A seller row whose updated_at differs from created_at finished
    onboarding (the completion marker bumps updated_at only)."""
    if not seller:
        return False
    created = seller.get("created_at")
    updated = seller.get("updated_at")
    return bool(created and updated and updated != created)


async def _show_menu(chat_id: int, telegram_id: int, language: str | None = None) -> None:
    from domains.webhooks.telegram_listing import _seller_language, _t

    lang = language or _seller_language(SellerService, telegram_id, await get_state(chat_id))
    items = CatalogService.list_items_by_seller(telegram_id)
    count = len(items)
    await _send(
        chat_id, _t(lang, "menu_count", n=count) if count else _t(lang, "no_listings"), _menu_markup(count, lang)
    )


def _seller_exists(seller: dict | None) -> bool:
    """Supabase is the source of truth for registration. A cached Redis
    state must NEVER be trusted over the database: a missing seller row
    means the seller must go through registration, whatever the stale state
    says (live bug: a stale 'menu' state skipped registration and later
    publication failed with FK 23503)."""
    return bool(seller and seller.get("telegram_id"))


async def _handle_start(chat_id: int, telegram_id: int, username: str | None, display_name: str | None) -> None:
    from domains.webhooks.telegram_listing import SUPPORTED_LANGUAGES, _language_keyboard, _language_prompt_text, _t

    seller = SellerService.get_telegram_seller(telegram_id)
    if not _seller_exists(seller):
        await set_state(
            chat_id,
            {
                "step": "language",
                "telegram_id": telegram_id,
                "username": username,
                "name": None,
                "phone": None,
                "language": None,
            },
        )
        await _send(chat_id, _language_prompt_text(), _language_keyboard())
        return

    state = await get_state(chat_id) or {}
    step = state.get("step")
    if not _onboarding_complete(seller) and step in ("phone", "email"):
        preferred = seller.get("preferred_language")
        lang = preferred if preferred in SUPPORTED_LANGUAGES else state.get("language") or "en"
        state["language"] = lang
        await set_state(chat_id, state)
        await _send(chat_id, _t(lang, f"optional_{step}"), _skip_markup(lang))
        return

    # Keep active listing workflows for registered sellers. Discard any
    # leftover registration state so their next message cannot resume it.
    if step == "lang_select":
        step = state.pop("step_before_lang", None)
    if step in (None, "language", "lang_select", "consent", "contact", "persist_seller", "phone", "email"):
        state = {"telegram_id": telegram_id}
        step = "menu"

    preferred = seller.get("preferred_language")
    if preferred not in SUPPORTED_LANGUAGES:
        state.update(step="lang_select", step_before_lang=step, language=None)
        await set_state(chat_id, state)
        await _send(chat_id, _language_prompt_text(), _language_keyboard())
        return

    state.update(step=step, language=preferred)
    await set_state(chat_id, state)
    await _show_menu(chat_id, telegram_id, preferred)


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
    if state is None or state.get("step") in (None, "done", "menu", "published"):
        if text.startswith("/"):
            await _handle_start(chat_id, telegram_id, None, None)
            return
        # A registered seller with no live flow is asking a question: answer
        # it instead of re-sending the menu (or, at "published", saying
        # nothing at all).
        if _seller_exists(SellerService.get_telegram_seller(telegram_id)):
            from domains.webhooks.telegram_listing import answer_seller_question

            await answer_seller_question(chat_id, telegram_id, text, state)
            return
        # No live conversation (SPEC-082): free text after a cleared state is
        # treated as a consent answer so "Okay I want to register" works
        # without resending /start. Otherwise start the consent flow.
        if state is None:
            state = {"step": "consent", "telegram_id": telegram_id, "username": None, "name": None, "phone": None}
            await set_state(chat_id, state)
        else:
            await _handle_start(chat_id, telegram_id, None, None)
            return

    step = state.get("step")

    # SPEC-082 conversational flow steps route through the listing graph.
    if step in ("language", "lang_select"):
        # Text during language selection: re-prompt (buttons are the input).
        from domains.webhooks.telegram_listing import (
            _language_keyboard,
            _language_prompt_text,
            _review_keyboard,  # noqa: F401 (routing hint)
        )

        await _send(chat_id, _language_prompt_text(), _language_keyboard())
        return

    if step == "publish_confirm" and not state.get("publish_summary_token"):
        await _handle_start(chat_id, telegram_id, None, None)
        return

    if step in ("consent", "contact", "photos", "review", "min_price", "publish_confirm"):
        from domains.webhooks.telegram_listing import run_listing_step

        await run_listing_step(chat_id, telegram_id, state, text)
        return

    # SPEC-083 management flows.
    if step.startswith("mgmt_"):
        from domains.webhooks.telegram_listing import handle_management_text

        await handle_management_text(chat_id, telegram_id, state, text)
        return

    from domains.webhooks.telegram_listing import _seller_language, _t

    lang = _seller_language(SellerService, telegram_id, state)
    if step == "phone":
        digits = sum(ch.isdigit() for ch in text)
        if not _PHONE_RE.match(text.strip()) or digits < 7:
            await _send(chat_id, _t(lang, "invalid_phone_skip"))
            return
        state["phone"] = text.strip()
        state["step"] = "email"
        await set_state(chat_id, state)
        # Persist the phone as soon as it is collected (fail-closed contract).
        SellerService.update_seller_contact(telegram_id, phone=state["phone"])
        await _send(chat_id, _t(lang, "optional_email"), _skip_markup(lang))
        return

    if step == "email":
        if not _EMAIL_RE.match(text.strip()):
            await _send(chat_id, _t(lang, "invalid_email_skip"))
            return
        state["email"] = text.strip()
        await _complete_onboarding(chat_id, telegram_id, state)
        return


async def _handle_callback(chat_id: int, telegram_id: int, data: str) -> None:
    state = await get_state(chat_id) or {}
    from domains.webhooks.telegram_listing import _seller_language, _t, begin_listing

    lang = _seller_language(SellerService, telegram_id, state)
    if data == "flow:skip":
        step = state.get("step", "phone")
        if step == "phone":
            state["step"] = "email"
            state["phone"] = None
            await set_state(chat_id, state)
            await _send(chat_id, _t(lang, "optional_email"), _skip_markup(lang))
        elif step == "email":
            state["email"] = None
            await _complete_onboarding(chat_id, telegram_id, state)
        return

    # Day 2 (SPEC-082): Create Listing starts the real AI listing workflow.
    if data == "menu:create":
        await begin_listing(chat_id, telegram_id, state)
        return

    # menu:status/edit/delete are handled by SPEC-083 flows (routed above).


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

        if message.get("photo") and message.get("media_group_id"):
            await _process_turn(chat_id, telegram_id, message, callback, from_user)
        else:
            async with conversation_turn(chat_id):
                await _process_turn(chat_id, telegram_id, message, callback, from_user)
        await mark_update_done(update_id)
    except Exception:
        # Release the claim so Telegram's retry of this update is processed.
        await release_update(update_id)
        raise


async def _process_turn(chat_id: int, telegram_id: int, message: dict, callback: dict, from_user: dict) -> None:
    # SPEC-082 listing flow: photos and listing-step callbacks route into
    # the listing module when the chat is in that flow.
    state = await get_state(chat_id)

    if message.get("photo"):
        from domains.webhooks.telegram_listing import _seller_language, _t, handle_photo_message

        group = message.get("media_group_id")
        step = state.get("step") if state else None
        late_album_photo = bool(state and group and state.get("album_key") == f"tg:album:{chat_id}:{group}")
        if state and (step == "photos" or late_album_photo):
            await handle_photo_message(chat_id, telegram_id, state, message)
        elif step in (None, "done", "menu", "published") and _seller_exists(
            SellerService.get_telegram_seller(telegram_id)
        ):
            # A registered seller sent photos with no flow open: start a
            # listing with them instead of asking for a menu tap first.
            state = {
                "step": "photos",
                "telegram_id": telegram_id,
                "photos": [],
                "captions": [],
                "language": _seller_language(SellerService, telegram_id, state),
            }
            await set_state(chat_id, state)
            await handle_photo_message(chat_id, telegram_id, state, message)
        elif not group or redis_client.set(f"tg:album_hint:{chat_id}:{group}", "1", nx=True, ex=600):
            # One hint per album, not one per photo.
            await _send(chat_id, _t(_seller_language(SellerService, telegram_id, state), "create_photo_hint"))
        return

    text = message.get("text")
    if (text and text.startswith("/language")) or callback.get("data") == "menu:language":
        from domains.webhooks.telegram_listing import _language_keyboard, _language_prompt_text

        state = state or {"telegram_id": telegram_id, "language": None}
        if state.get("step") != "lang_select":
            state["step_before_lang"] = state.get("step")
        state["step"] = "lang_select"
        await set_state(chat_id, state)
        await _send(chat_id, _language_prompt_text(), _language_keyboard())
        return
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
        data = callback["data"]
        step = state.get("step") if state else None
        if step in ("language", "lang_select") and not data.startswith("lang:"):
            return
        if data.startswith("lang:") and step not in ("language", "lang_select"):
            return
        if data == "menu:create" and not _seller_exists(SellerService.get_telegram_seller(telegram_id)):
            await _handle_start(chat_id, telegram_id, from_user.get("username"), from_user.get("first_name"))
            return
        handled = False
        if state and state.get("step") in (
            "photos",
            "review",
            "min_price",
            "publish_confirm",
            "language",
            "lang_select",
            "mgmt_edit_pick",
            "mgmt_edit_field",
            "mgmt_edit_value",
            "mgmt_edit_confirm",
            "mgmt_delete_pick",
            "mgmt_delete_confirm",
            "mgmt_ship_pick",
            "mgmt_ship_details",
            "mgmt_ship_confirm",
        ):
            from domains.webhooks.telegram_listing import handle_callback

            handled = await handle_callback(chat_id, telegram_id, state, callback["data"])
        elif (
            callback["data"].startswith("lang:")
            or callback["data"]
            in (
                "menu:status",
                "menu:edit",
                "menu:delete",
                "menu:ship",
                "mgmt:confirm_ship",
                "mgmt:back_to_menu",
                "mgmt:confirm_edit",
                "mgmt:confirm_delete",
                "mgmt:cancel",
                "mgmt:edit_details",
                "mgmt:review_final",
            )
            or callback["data"].startswith("mgmt:do_publish:")
        ):
            # SPEC-083: management flows run outside the listing-draft steps.
            from domains.webhooks.telegram_listing import handle_callback

            handled = await handle_callback(chat_id, telegram_id, state or {}, callback["data"])
        if not handled:
            await _handle_callback(chat_id, telegram_id, callback["data"])
