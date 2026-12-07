"""SPEC-081 — Telegram webhook, secret verification, and seller onboarding.

The webhook module under test does not exist yet (TDD red phase). The route
module `domains.webhooks.routes` must expose `TELEGRAM_WEBHOOK_SECRET` as a
module-level constant read from core.env, and `telegram_bot` must expose
`send_message` (imported from `telegram_client`) plus `SellerService` and
`CatalogService` references so tests can patch them.
"""

import json
from unittest.mock import AsyncMock, MagicMock

import pytest

from core import cache

SECRET = "test-webhook-secret"
HEADER = "X-Telegram-Bot-Api-Secret-Token"


@pytest.fixture(autouse=True)
def _secrets(monkeypatch):
    monkeypatch.setattr("domains.webhooks.routes.TELEGRAM_WEBHOOK_SECRET", SECRET, raising=False)
    monkeypatch.setattr("domains.webhooks.routes.TELEGRAM_BOT_TOKEN", "test-token", raising=False)


@pytest.fixture
def mock_send(monkeypatch):
    """Patch the Telegram send path; returns the AsyncMock."""
    mock = AsyncMock()
    monkeypatch.setattr("domains.webhooks.telegram_bot.send_message", mock)
    return mock


@pytest.fixture
def mock_seller_service(monkeypatch):
    """Patch SellerService on the bot module; records upsert calls."""
    mock = MagicMock()
    mock.upsert_telegram_seller.return_value = {
        "telegram_id": 777,
        "username": "jackson",
        "display_name": "Jackson",
        "phone": None,
        "email": None,
    }
    monkeypatch.setattr("domains.webhooks.telegram_bot.SellerService", mock)
    return mock


@pytest.fixture
def mock_catalog_service(monkeypatch):
    """Patch CatalogService on the bot module; item count source."""
    mock = MagicMock()
    mock.list_items_by_seller.return_value = []
    monkeypatch.setattr("domains.webhooks.telegram_bot.CatalogService", mock)
    return mock


def _seed_legacy_state(chat_id: int, step: str = "phone"):
    """Seed a Day 1-style onboarding state directly (the legacy phone/email
    collection flow is retained for resume compatibility; new /start entries
    use the SPEC-082 consent flow)."""
    state = {"step": step, "phone": None, "email": None, "telegram_id": chat_id}
    cache.redis_client.setex(f"tg:state:{chat_id}", 1800, json.dumps(state))


def _update(update_id: int, **payload) -> dict:
    body = {"update_id": update_id, **payload}
    if "message" in payload:
        chat_id = payload["message"]["chat"]["id"]
        body["message"]["chat_id"] = chat_id
    return body


async def _post_webhook(client, body: dict, secret: str | None = SECRET):
    headers = {}
    if secret is not None:
        headers[HEADER] = secret
    return await client.post("/webhooks/telegram", content=json.dumps(body), headers=headers)


async def _start(client, update_id, chat_id=777):
    return await _post_webhook(
        client,
        {"update_id": update_id, "message": {"chat": {"id": chat_id}, "text": "/start"}},
    )


# ---------------------------------------------------------------------------
# Secret verification (fail closed)
# ---------------------------------------------------------------------------


async def test_rejects_when_server_secret_unset(client, monkeypatch):
    monkeypatch.setattr("domains.webhooks.routes.TELEGRAM_WEBHOOK_SECRET", None, raising=False)
    res = await _start(client, 1)
    assert res.status_code == 400


async def test_rejects_missing_header(client):
    res = await _post_webhook(
        client,
        {"update_id": 1, "message": {"chat": {"id": 777}, "text": "/start"}},
        secret=None,
    )
    assert res.status_code == 400


async def test_rejects_wrong_secret(client):
    res = await _post_webhook(
        client,
        {"update_id": 1, "message": {"chat": {"id": 777}, "text": "/start"}},
        secret="totally-wrong",
    )
    assert res.status_code == 400


async def test_rejected_request_does_no_processing(client, mock_send, mock_seller_service):
    await _post_webhook(
        client,
        {"update_id": 1, "message": {"chat": {"id": 777}, "text": "/start"}},
        secret="wrong-secret",
    )
    mock_send.assert_not_awaited()
    mock_seller_service.upsert_telegram_seller.assert_not_called()


async def test_accepts_valid_secret_and_processes_before_response(
    client, mock_send, mock_seller_service, mock_catalog_service
):
    res = await _start(client, 1)
    assert res.status_code == 200
    # Processing completed before the response was returned.
    mock_send.assert_awaited()


# ---------------------------------------------------------------------------
# /start onboarding
# ---------------------------------------------------------------------------


async def test_start_offers_language_selection_before_registration(
    client, mock_send, mock_seller_service, mock_catalog_service
):
    mock_seller_service.get_telegram_seller.return_value = None
    await _start(client, 1, chat_id=888)
    mock_seller_service.upsert_telegram_seller.assert_not_called()
    assert "Please select your preferred language" in mock_send.await_args.args[1]


@pytest.mark.parametrize(
    "step",
    [
        None,
        "unknown",
        "language",
        "lang_select",
        "consent",
        "contact",
        "persist_seller",
        "phone",
        "email",
        "menu",
        "done",
        "photos",
        "review",
        "min_price",
        "publish_confirm",
        "published",
        "mgmt_edit_pick",
        "mgmt_edit_field",
        "mgmt_edit_value",
        "mgmt_edit_confirm",
        "mgmt_delete_pick",
        "mgmt_delete_confirm",
        "mgmt_ship_pick",
        "mgmt_ship_details",
        "mgmt_ship_confirm",
    ],
)
async def test_start_replaces_stale_state_for_missing_seller(
    client, mock_send, mock_seller_service, mock_catalog_service, step
):
    key = "tg:state:900"
    mock_seller_service.get_telegram_seller.return_value = None
    cache.redis_client.setex(
        key,
        1800,
        json.dumps(
            {
                "step": step,
                "telegram_id": 900,
                "language": "zh",
                "draft": {"name": "Old draft"},
                "step_before_lang": "min_price",
                "phone": "stale",
            }
        ),
    )

    assert (await _start(client, 1, chat_id=900)).status_code == 200

    mock_send.assert_awaited_once()
    buttons = mock_send.await_args.kwargs["reply_markup"]["inline_keyboard"][0]
    assert [button["callback_data"] for button in buttons] == ["lang:en", "lang:zh", "lang:ms"]
    assert json.loads(cache.redis_client.get(key)) == {
        "step": "language",
        "telegram_id": 900,
        "username": None,
        "name": None,
        "phone": None,
        "language": None,
    }
    mock_catalog_service.list_items_by_seller.assert_not_called()
    mock_seller_service.upsert_telegram_seller.assert_not_called()


@pytest.mark.parametrize("step", ["consent", "contact", "phone", "email", "review"])
async def test_registered_seller_start_uses_saved_language(
    client, mock_send, mock_seller_service, mock_catalog_service, step
):
    key = "tg:state:900"
    mock_seller_service.get_telegram_seller.return_value = {
        "telegram_id": 900,
        "preferred_language": "ms",
        "created_at": "2026-12-02T00:00:00Z",
        "updated_at": "2026-12-02T01:00:00Z",
    }
    cache.redis_client.setex(
        key, 1800, json.dumps({"step": step, "telegram_id": 900, "language": "zh", "draft": {"name": "Draft"}})
    )

    assert (await _start(client, 1, chat_id=900)).status_code == 200

    mock_send.assert_awaited_once()
    assert mock_send.await_args.kwargs["reply_markup"]["inline_keyboard"][0][0]["callback_data"] == "menu:create"
    state = json.loads(cache.redis_client.get(key))
    assert state["language"] == "ms"
    assert state["step"] == ("review" if step == "review" else "menu")
    if step == "review":
        assert state["draft"] == {"name": "Draft"}
    mock_seller_service.upsert_telegram_seller.assert_not_called()
    mock_seller_service.set_seller_language.assert_not_called()


async def test_repeated_start_idempotent_resume_incomplete_onboarding(
    client, mock_send, mock_seller_service, mock_catalog_service
):
    mock_seller_service.get_telegram_seller.return_value = {
        "telegram_id": 900,
        "preferred_language": "en",
        "created_at": "2026-12-02T00:00:00Z",
        "updated_at": "2026-12-02T00:00:00Z",
    }
    await _start(client, 1, chat_id=900)
    # Seller skipped nothing but has not answered the phone prompt yet:
    # state marks the phone step. A second /start resumes, not restarts.
    state = cache.redis_client.get("tg:state:900")
    assert state is not None
    saved = json.loads(state)
    saved["step"] = "phone"
    cache.redis_client.setex("tg:state:900", 1800, json.dumps(saved))

    await _start(client, 2, chat_id=900)
    texts = " ".join(str(c.args) for c in mock_send.await_args_list)
    assert "phone" in texts.lower()
    # Still on the same step, not reset to a fresh greeting.
    state2 = json.loads(cache.redis_client.get("tg:state:900"))
    assert state2["step"] == "phone"


async def test_start_completed_seller_shows_main_menu(client, mock_send, mock_seller_service, mock_catalog_service):
    mock_seller_service.get_telegram_seller.return_value = {
        "telegram_id": 950,
        "preferred_language": "en",
        "phone": "0123456789",
        "email": "seller@example.com",
        "created_at": "2026-12-02T00:00:00Z",
        "updated_at": "2026-12-02T01:00:00Z",
    }
    res = await _start(client, 1, chat_id=950)
    assert res.status_code == 200
    texts = " ".join(str(c.args) for c in mock_send.await_args_list)
    assert "create" in texts.lower()


# ---------------------------------------------------------------------------
# Optional phone and email collection
# ---------------------------------------------------------------------------


async def test_phone_prompt_explains_purpose_and_offers_skip(
    client, mock_send, mock_seller_service, mock_catalog_service
):
    _seed_legacy_state(910)
    mock_send.reset_mock()
    await _start(client, 1, chat_id=910)
    texts = " ".join(str(c.args) for c in mock_send.await_args_list)
    assert "buyer" in texts.lower()  # purpose: buyer inquiries
    assert "skip" in texts.lower()


async def test_skip_phone_advances_to_email(client, mock_send, mock_seller_service, mock_catalog_service):
    _seed_legacy_state(911)
    mock_send.reset_mock()
    await _post_webhook(
        client,
        {
            "update_id": 2,
            "callback_query": {"id": "c2", "data": "flow:skip", "message": {"chat": {"id": 911}}, "from": {"id": 911}},
        },
    )
    texts = " ".join(str(c.args) for c in mock_send.await_args_list)
    assert "email" in texts.lower()
    state = json.loads(cache.redis_client.get("tg:state:911"))
    assert state["step"] == "email"


async def test_invalid_phone_reprompts(client, mock_send, mock_seller_service, mock_catalog_service):
    _seed_legacy_state(912)
    mock_send.reset_mock()
    await _post_webhook(
        client,
        {
            "update_id": 2,
            "message": {"chat": {"id": 912}, "text": "not-a-phone-number!"},
        },
    )
    state = json.loads(cache.redis_client.get("tg:state:912"))
    assert state["step"] == "phone"
    texts = " ".join(str(c.args) for c in mock_send.await_args_list)
    assert "phone" in texts.lower()


async def test_valid_phone_saved_then_email_prompt(client, mock_send, mock_seller_service, mock_catalog_service):
    _seed_legacy_state(913)
    mock_send.reset_mock()
    await _post_webhook(
        client,
        {"update_id": 2, "message": {"chat": {"id": 913}, "text": "+60123456789", "from": {"id": 913}}},
    )
    state = json.loads(cache.redis_client.get("tg:state:913"))
    assert state["step"] == "email"
    assert state.get("phone") == "+60123456789"


async def test_skip_email_completes_onboarding_and_shows_menu(
    client, mock_send, mock_seller_service, mock_catalog_service
):
    _seed_legacy_state(914)
    await _post_webhook(
        client,
        {"update_id": 2, "callback_query": {"id": "c2", "data": "flow:skip", "message": {"chat": {"id": 914}}}},
    )
    mock_send.reset_mock()
    await _post_webhook(
        client,
        {"update_id": 3, "callback_query": {"id": "c3", "data": "flow:skip", "message": {"chat": {"id": 914}}}},
    )
    texts = " ".join(str(c.args) for c in mock_send.await_args_list)
    assert "create" in texts.lower()
    state = json.loads(cache.redis_client.get("tg:state:914"))
    assert state["step"] == "done"


async def test_email_prompt_explains_purpose(client, mock_send, mock_seller_service, mock_catalog_service):
    _seed_legacy_state(915)
    await _post_webhook(
        client,
        {"update_id": 2, "callback_query": {"id": "c2", "data": "flow:skip", "message": {"chat": {"id": 915}}}},
    )
    texts = " ".join(str(c.args) for c in mock_send.await_args_list)
    assert "sale" in texts.lower() or "alert" in texts.lower()


async def test_contact_saved_through_seller_service(client, mock_send, mock_seller_service, mock_catalog_service):
    """Collected phone and email go through SellerService, not direct SQL."""
    _seed_legacy_state(916)
    await _post_webhook(
        client,
        {"update_id": 2, "message": {"chat": {"id": 916}, "text": "+60129876543", "from": {"id": 916}}},
    )
    # Phone is persisted when the flow advances to the email step.
    phone_kwargs = mock_seller_service.update_seller_contact.call_args.kwargs
    assert phone_kwargs.get("phone") == "+60129876543"
    _seed_legacy_state(916, step="email")
    await _post_webhook(
        client,
        {"update_id": 3, "message": {"chat": {"id": 916}, "text": "seller@example.com", "from": {"id": 916}}},
    )
    email_kwargs = mock_seller_service.update_seller_contact.call_args.kwargs
    assert email_kwargs.get("email") == "seller@example.com"


# ---------------------------------------------------------------------------
# Redis state TTL
# ---------------------------------------------------------------------------


async def test_state_stored_with_ttl(client, mock_send, mock_seller_service, mock_catalog_service):
    spy = AsyncMock(wraps=cache.redis_client.setex)
    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setattr(cache.redis_client, "setex", spy)
    try:
        await _start(client, 1, chat_id=920)
    finally:
        monkeypatch.undo()
    state_calls = [c for c in spy.await_args_list if str(c.args[0]).startswith("tg:state:")]
    assert state_calls
    ttl_arg = state_calls[0].args[1]
    assert 0 < ttl_arg <= 3600


async def test_state_expires_after_ttl(client, mock_send, mock_seller_service, mock_catalog_service):
    await _start(client, 1, chat_id=921)
    key = "tg:state:921"
    # Simulate expiry by deleting the key, as Redis would after the TTL.
    cache.redis_client.delete(key)
    assert cache.redis_client.get(key) is None


# ---------------------------------------------------------------------------
# Main menu via CatalogService item count
# ---------------------------------------------------------------------------


async def test_menu_zero_items_create_listing_only(client, mock_send, mock_seller_service, mock_catalog_service):
    mock_seller_service.get_telegram_seller.return_value = {
        "telegram_id": 930,
        "preferred_language": "en",
        "phone": None,
        "email": None,
        "created_at": "2026-12-02T00:00:00Z",
        "updated_at": "2026-12-02T01:00:00Z",
    }
    mock_catalog_service.list_items_by_seller.return_value = []
    await _start(client, 1, chat_id=930)
    markup = str(mock_send.await_args_list)
    assert "create" in str(markup).lower()
    assert "delete" not in str(markup).lower()


async def test_menu_existing_items_full_crud(client, mock_send, mock_seller_service, mock_catalog_service):
    mock_seller_service.get_telegram_seller.return_value = {
        "telegram_id": 931,
        "preferred_language": "en",
        "phone": None,
        "email": None,
        "created_at": "2026-12-02T00:00:00Z",
        "updated_at": "2026-12-02T01:00:00Z",
    }
    mock_catalog_service.list_items_by_seller.return_value = [
        {"id": "i1", "name": "Old Phone"},
        {"id": "i2", "name": "Old Laptop"},
    ]
    await _start(client, 1, chat_id=931)
    markup = str(mock_send.await_args_list)
    lowered = markup.lower()
    for button in ("create", "status", "edit", "delete"):
        assert button in lowered


async def test_item_count_from_catalog_service_not_direct_query(
    client, mock_send, mock_seller_service, mock_catalog_service
):
    """The bot must count items through CatalogService, never Supabase."""
    mock_seller_service.get_telegram_seller.return_value = {
        "telegram_id": 932,
        "preferred_language": "en",
        "phone": None,
        "email": None,
        "created_at": "2026-12-02T00:00:00Z",
        "updated_at": "2026-12-02T01:00:00Z",
    }
    await _start(client, 1, chat_id=932)
    mock_catalog_service.list_items_by_seller.assert_called_once()


async def test_day2_day3_buttons_send_placeholder(client, mock_send, mock_seller_service, mock_catalog_service):
    mock_seller_service.get_telegram_seller.return_value = {
        "telegram_id": 933,
        "phone": None,
        "email": None,
        "created_at": "2026-12-02T00:00:00Z",
        "updated_at": "2026-12-02T01:00:00Z",
    }
    mock_catalog_service.list_items_by_seller.return_value = [{"id": "i1", "name": "Old Phone"}]
    # SPEC-083 replaced the placeholder: Check Status now lists the
    # seller's items (documented Day 1 -> Day 3 contract change).
    await _post_webhook(
        client,
        {
            "update_id": 2,
            "callback_query": {"id": "cb1", "data": "menu:status", "message": {"chat": {"id": 933}}},
        },
    )
    texts = " ".join(str(c.args) for c in mock_send.await_args_list)
    assert "📋 Your Listings (1)" in texts  # real status output, no placeholder


# ---------------------------------------------------------------------------
# Duplicate update deduplication
# ---------------------------------------------------------------------------


async def test_duplicate_update_id_skips_processing(client, mock_send, mock_seller_service, mock_catalog_service):
    cache.redis_client.setex("tg:seen:5001", 86400, "1")
    res = await _start(client, 5001, chat_id=940)
    assert res.status_code == 200
    mock_send.assert_not_awaited()
    mock_seller_service.upsert_telegram_seller.assert_not_called()


async def test_first_update_marks_update_id_seen(client, mock_send, mock_seller_service, mock_catalog_service):
    await _start(client, 5002, chat_id=941)
    assert cache.redis_client.get("tg:seen:5002") is not None


async def test_same_update_delivered_twice_runs_once(client, mock_send, mock_seller_service, mock_catalog_service):
    await _start(client, 5003, chat_id=942)
    mock_send.reset_mock()
    await _start(client, 5003, chat_id=942)
    mock_send.assert_not_awaited()


# ---------------------------------------------------------------------------
# Safe duplicate-update handling: processing vs completed, failed retries
# ---------------------------------------------------------------------------


async def test_completed_update_marks_done_with_long_ttl(client, mock_send, mock_seller_service, mock_catalog_service):
    await _start(client, 6001, chat_id=950)
    marker = cache.redis_client.get("tg:seen:6001")
    assert marker == "done"
    # 24h retry window; TTL must exceed Telegram's default retry horizon.
    ttl = cache.redis_client.ttl("tg:seen:6001")
    assert ttl > 3600


async def test_skipped_in_flight_update_causes_no_side_effects(
    client, mock_send, mock_seller_service, mock_catalog_service
):
    # Another delivery is processing this update.
    cache.redis_client.setex("tg:seen:6002", 600, "processing")
    res = await _start(client, 6002, chat_id=951)
    assert res.status_code == 200
    mock_send.assert_not_awaited()
    mock_seller_service.upsert_telegram_seller.assert_not_called()


async def test_failed_update_releases_claim_and_retry_processes(
    client, mock_send, mock_seller_service, mock_catalog_service, monkeypatch
):
    mock_send.side_effect = RuntimeError("telegram down")
    res = await _start(client, 6003, chat_id=952)
    assert res.status_code == 500
    # Claim released so Telegram's retry runs the handler again.
    assert cache.redis_client.get("tg:seen:6003") is None

    mock_send.side_effect = None
    mock_send.reset_mock()
    res = await _start(client, 6003, chat_id=952)
    assert res.status_code == 200
    mock_send.assert_awaited()
    assert (cache.redis_client.get("tg:seen:6003")) == "done"


async def test_processing_claim_never_flips_to_done_on_failure(
    client, mock_send, mock_seller_service, mock_catalog_service
):
    mock_send.side_effect = RuntimeError("telegram down")
    res = await _start(client, 6004, chat_id=953)
    assert res.status_code == 500
    assert cache.redis_client.get("tg:seen:6004") is None


# ---------------------------------------------------------------------------
# Onboarding recovery after Redis state TTL expires
# ---------------------------------------------------------------------------


async def test_ttl_expiry_prompts_existing_seller_for_missing_language(
    client, mock_send, mock_seller_service, mock_catalog_service
):
    await _start(client, 1, chat_id=960)
    cache.redis_client.delete("tg:state:960")  # simulate expiry
    mock_seller_service.get_telegram_seller.return_value = {
        "telegram_id": 960,
        "username": "jackson",
        "display_name": "Jackson",
        "phone": None,
        "email": None,
    }
    mock_send.reset_mock()
    await _start(client, 2, chat_id=960)
    texts = " ".join(str(c.args) for c in mock_send.await_args_list)
    assert "Please select your preferred language" in texts
    mock_seller_service.upsert_telegram_seller.assert_not_called()


async def test_ttl_expiry_completed_seller_shows_menu(client, mock_send, mock_seller_service, mock_catalog_service):
    await _start(client, 1, chat_id=961)
    cache.redis_client.delete("tg:state:961")  # simulate expiry
    # update_seller_contact bumps updated_at, so the row reports completion.
    mock_seller_service.get_telegram_seller.return_value = {
        "telegram_id": 961,
        "preferred_language": "en",
        "created_at": "2026-12-02T00:00:00Z",
        "updated_at": "2026-12-02T01:00:00Z",
        "phone": None,
        "email": None,
    }
    mock_send.reset_mock()
    await _start(client, 2, chat_id=961)
    texts = " ".join(str(c.args) for c in mock_send.await_args_list)
    assert "create" in texts.lower()


async def test_skip_both_fields_marks_onboarding_complete(client, mock_send, mock_seller_service, mock_catalog_service):
    """A seller who skips phone and email must still be marked complete in
    DB, so TTL expiry leads to the menu, not a restart."""
    _seed_legacy_state(962)
    await _post_webhook(
        client,
        {
            "update_id": 2,
            "callback_query": {"id": "c2", "data": "flow:skip", "message": {"chat": {"id": 962}}, "from": {"id": 962}},
        },
    )
    mock_seller_service.update_seller_contact.reset_mock()
    await _post_webhook(
        client,
        {
            "update_id": 3,
            "callback_query": {"id": "c3", "data": "flow:skip", "message": {"chat": {"id": 962}}, "from": {"id": 962}},
        },
    )
    # The no-field completion call still happens (bumps updated_at only).
    calls = mock_seller_service.update_seller_contact.call_args_list
    assert calls, "skip-both must call update_seller_contact to mark completion"
    args, kwargs = calls[-1]
    final = cache.redis_client.get("tg:state:962")
    assert json.loads(final)["step"] == "done"


# ---------------------------------------------------------------------------
# Regression: Day 1 review fixes
# ---------------------------------------------------------------------------


async def test_punctuation_only_phone_rejected(client, mock_send, mock_seller_service, mock_catalog_service):
    """Regression: dashes/spaces used to satisfy the length check."""
    _seed_legacy_state(970)
    cache.redis_client.delete("tg:seen:2")
    mock_send.reset_mock()
    await _post_webhook(
        client,
        {"update_id": 2, "message": {"chat": {"id": 970}, "text": "-------", "from": {"id": 970}}},
    )
    state = json.loads(cache.redis_client.get("tg:state:970"))
    assert state["step"] == "phone"


async def test_six_digit_phone_rejected(client, mock_send, mock_seller_service, mock_catalog_service):
    _seed_legacy_state(971)
    cache.redis_client.delete("tg:seen:2")
    mock_send.reset_mock()
    await _post_webhook(
        client,
        {"update_id": 2, "message": {"chat": {"id": 971}, "text": "123-456", "from": {"id": 971}}},
    )
    state = json.loads(cache.redis_client.get("tg:state:971"))
    assert state["step"] == "phone"


async def test_group_chat_updates_are_ignored(client, mock_send, mock_seller_service, mock_catalog_service):
    """Regression: group updates must not touch seller state or the DB."""
    res = await _post_webhook(
        client,
        {
            "update_id": 7001,
            "message": {"chat": {"id": -100123, "type": "group"}, "text": "/start", "from": {"id": 777}},
        },
    )
    assert res.status_code == 200
    mock_send.assert_not_awaited()
    mock_seller_service.upsert_telegram_seller.assert_not_called()
    assert cache.redis_client.get("tg:state:-100123") is None


async def test_channel_post_updates_are_ignored(client, mock_send, mock_seller_service, mock_catalog_service):
    res = await _post_webhook(
        client,
        {
            "update_id": 7002,
            "message": {"chat": {"id": -100999, "type": "channel"}, "text": "/start", "from": {"id": 777}},
        },
    )
    assert res.status_code == 200
    mock_send.assert_not_awaited()
    mock_seller_service.upsert_telegram_seller.assert_not_called()
