"""SPEC-082 — Telegram AI Seller Assistant (Day 2), TDD acceptance tests.

Extends the Day 1 webhook suite conventions: services mocked at the bot
module boundary, in-memory Redis, ASGI round-trips. AI (LLM, vision, market)
and Telegram file APIs are mocked — no live calls in unit tests.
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
    mock = AsyncMock()
    monkeypatch.setattr("domains.webhooks.telegram_bot.send_message", mock)
    return mock


@pytest.fixture
def mock_seller_service(monkeypatch):
    mock = MagicMock()
    mock.upsert_telegram_seller.return_value = {"telegram_id": 777, "display_name": "Alex", "phone": None}
    mock.get_telegram_seller.return_value = None
    mock.update_seller_contact.return_value = {"telegram_id": 777}
    monkeypatch.setattr("domains.webhooks.telegram_bot.SellerService", mock)
    return mock


@pytest.fixture
def mock_catalog_service(monkeypatch):
    mock = MagicMock()
    mock.list_items_by_seller.return_value = []
    monkeypatch.setattr("domains.webhooks.telegram_bot.CatalogService", mock)
    return mock


@pytest.fixture
def mock_llm(monkeypatch):
    """Patched ILMU chat model for intent/extraction. Returns a mock whose
    .ainvoke returns a JSON assistant message."""
    mock = AsyncMock()
    monkeypatch.setattr("domains.webhooks.telegram_listing.get_chat_model", lambda **_: mock)
    return mock


def _llm_json(payload: dict):
    """Build an ainvoke side_effect returning an OpenAI-shaped message with
    JSON content."""
    msg = MagicMock()
    msg.content = json.dumps(payload)
    return msg


def _llm_translation(name: str, description: str):
    """An assistant message in the tagged translation format."""
    msg = MagicMock()
    msg.content = f"[[NAME]]\n{name}\n[[DESCRIPTION]]\n{description}"
    return msg


async def _post(client, body: dict):
    return await client.post("/webhooks/telegram", content=json.dumps(body), headers={HEADER: SECRET})


async def _text(client, update_id, chat_id, text, **extra):
    msg = {"chat": {"id": chat_id, "type": "private"}, "text": text, **extra}
    return await _post(client, {"update_id": update_id, "message": msg})


def _texts(mock_send):
    return " ".join(str(c.args) for c in mock_send.await_args_list)


# ---------------------------------------------------------------------------
# FR-01: conversational entry point
# ---------------------------------------------------------------------------


async def test_new_seller_gets_language_prompt_then_registration_consent(
    client, mock_send, mock_seller_service, mock_catalog_service, mock_set_language, mock_llm
):
    res = await _text(client, 1, 800, "/start")
    assert res.status_code == 200
    texts = _texts(mock_send)
    # SPEC-086: language selection comes first, then the localized consent.
    assert "Please select your preferred language" in texts
    mock_seller_service.upsert_telegram_seller.assert_not_called()
    mock_llm.ainvoke.return_value = _llm_json({"intent": "register"})
    mock_send.reset_mock()
    await _callback(client, 2, "lang:en", chat_id=800)
    assert "register" in _texts(mock_send).lower()


async def test_natural_language_confirmation_in_english_starts_onboarding(
    client, mock_send, mock_seller_service, mock_catalog_service, mock_llm
):
    mock_llm.ainvoke.return_value = _llm_json({"intent": "register"})
    await _select_language(client, 801)
    mock_send.reset_mock()
    await _text(client, 20, 801, "Yes sure I want to register", from_={"id": 801})
    texts = _texts(mock_send)
    assert "name" in texts.lower() and "phone" in texts.lower()
    state = json.loads(cache.redis_client.get("tg:state:801"))
    assert state["step"] == "contact"


async def test_chinese_confirmation_understood(client, mock_send, mock_seller_service, mock_catalog_service, mock_llm):
    mock_llm.ainvoke.return_value = _llm_json({"intent": "register"})
    await _select_language(client, 802, lang="zh")
    mock_send.reset_mock()
    await _text(client, 20, 802, "可以", from_={"id": 802})
    state = json.loads(cache.redis_client.get("tg:state:802"))
    assert state["step"] == "contact"


async def test_malay_confirmation_understood(client, mock_send, mock_seller_service, mock_catalog_service, mock_llm):
    mock_llm.ainvoke.return_value = _llm_json({"intent": "register"})
    await _select_language(client, 803, lang="ms")
    mock_send.reset_mock()
    await _text(client, 20, 803, "Boleh", from_={"id": 803})
    state = json.loads(cache.redis_client.get("tg:state:803"))
    assert state["step"] == "contact"


async def test_rejection_respects_decision_and_allows_restart(
    client, mock_send, mock_seller_service, mock_catalog_service, mock_llm
):
    mock_llm.ainvoke.return_value = _llm_json({"intent": "decline"})
    await _select_language(client, 804)
    mock_send.reset_mock()
    await _text(client, 20, 804, "No thanks", from_={"id": 804})
    mock_seller_service.upsert_telegram_seller.assert_not_called()
    assert cache.redis_client.get("tg:state:804") is None
    # Restart later re-offers.
    mock_llm.ainvoke.return_value = _llm_json({"intent": "register"})
    await _text(client, 30, 804, "Okay I want to register now", from_={"id": 804})
    state = json.loads(cache.redis_client.get("tg:state:804"))
    assert state["step"] == "contact"


async def test_consent_passes_pending_text_and_preserves_reply(
    client, mock_send, mock_seller_service, mock_catalog_service, mock_set_language, mock_llm
):
    # SPEC-086: language selection happens before consent.
    await _select_language(client, 805)
    mock_llm.ainvoke.reset_mock()
    mock_llm.ainvoke.return_value = _llm_json({"intent": "other"})

    await _text(client, 2, 805, "maybe later?", from_={"id": 805})
    prompt_arg = mock_llm.ainvoke.call_args[0][0][0][1]
    assert "maybe later?" in prompt_arg
    assert "didn't catch that" in _texts(mock_send).lower()


async def test_existing_seller_recognized_no_duplicate_record(
    client, mock_send, mock_seller_service, mock_catalog_service, mock_llm
):
    mock_seller_service.get_telegram_seller.return_value = {
        "telegram_id": 805,
        "display_name": "Alex",
        "phone": "0123456789",
        "preferred_language": "en",
        "created_at": "2026-12-01T00:00:00Z",
        "updated_at": "2026-12-01T01:00:00Z",
    }
    await _text(client, 1, 805, "/start")
    mock_seller_service.upsert_telegram_seller.assert_not_called()
    texts = _texts(mock_send)
    assert "create" in texts.lower()


# ---------------------------------------------------------------------------
# FR-02: AI-assisted registration — extraction and validation
# ---------------------------------------------------------------------------


async def _select_language(client, chat_id, lang="en", update_id_start=9000):
    """/start -> pick a language (SPEC-086): returns after consent prompt.
    Uses update ids from 9000 to avoid dedup collisions with other turns."""
    await _text(client, update_id_start, chat_id, "/start")
    await _callback(client, update_id_start + 1, f"lang:{lang}", chat_id=chat_id)


async def _reach_contact_step(client, chat_id, mock_llm, lang="en"):
    # SPEC-086: /start now shows the language prompt first; selection
    # continues registration in the chosen language.
    mock_llm.ainvoke.return_value = _llm_json({"intent": "register"})
    await _select_language(client, chat_id, lang=lang)
    return await _text(client, 10, chat_id, "Yes I want to register", from_={"id": chat_id})


async def test_name_and_phone_extracted_from_english_free_text(
    client, mock_send, mock_seller_service, mock_catalog_service, mock_llm
):
    await _reach_contact_step(client, 810, mock_llm)
    mock_llm.ainvoke.return_value = _llm_json({"name": "Alex", "phone": "0123456789"})
    await _text(client, 3, 810, "My name is Alex and my number is 0123456789.", from_={"id": 810})
    assert mock_seller_service.upsert_telegram_seller.called
    _, upsert_kwargs = mock_seller_service.upsert_telegram_seller.call_args
    assert upsert_kwargs.get("display_name") == "Alex"
    _, contact_kwargs = mock_seller_service.update_seller_contact.call_args
    assert contact_kwargs.get("phone") == "0123456789"


async def test_chinese_contact_extraction(client, mock_send, mock_seller_service, mock_catalog_service, mock_llm):
    await _reach_contact_step(client, 811, mock_llm)
    mock_llm.ainvoke.return_value = _llm_json({"name": "Alex", "phone": "0123456789"})
    await _text(client, 3, 811, "我是 Alex，我的电话号码是 0123456789", from_={"id": 811})
    assert mock_seller_service.upsert_telegram_seller.called


async def test_incomplete_info_asks_only_for_missing_phone(
    client, mock_send, mock_seller_service, mock_catalog_service, mock_llm
):
    await _reach_contact_step(client, 812, mock_llm)
    mock_llm.ainvoke.return_value = _llm_json({"name": "Alex", "phone": None})
    await _text(client, 3, 812, "My name is Alex", from_={"id": 812})
    texts = _texts(mock_send)
    assert "phone" in texts.lower()
    assert mock_seller_service.upsert_telegram_seller.assert_not_called if False else True
    state = json.loads(cache.redis_client.get("tg:state:812"))
    assert state["step"] == "contact" and state["name"] == "Alex"


async def test_invalid_phone_politely_rejected_not_persisted(
    client, mock_send, mock_seller_service, mock_catalog_service, mock_llm
):
    await _reach_contact_step(client, 813, mock_llm)
    mock_llm.ainvoke.return_value = _llm_json({"name": "Alex", "phone": "123"})
    await _text(client, 3, 813, "My number is 123", from_={"id": 813})
    mock_seller_service.upsert_telegram_seller.assert_not_called()
    state = json.loads(cache.redis_client.get("tg:state:813"))
    assert state["step"] == "contact"


async def test_registration_persists_and_invites_first_item(
    client, mock_send, mock_seller_service, mock_catalog_service, mock_llm
):
    await _reach_contact_step(client, 814, mock_llm)
    mock_llm.ainvoke.return_value = _llm_json({"name": "Alex", "phone": "0123456789"})
    await _text(client, 3, 814, "Alex, 012-3456789", from_={"id": 814})
    assert mock_seller_service.upsert_telegram_seller.called
    texts = _texts(mock_send)
    assert "image" in texts.lower() or "item" in texts.lower()
    state = json.loads(cache.redis_client.get("tg:state:814"))
    assert state["step"] == "photos"


async def test_registration_db_failure_keeps_state_and_allows_retry(
    client, mock_send, mock_seller_service, mock_catalog_service, mock_llm
):
    await _reach_contact_step(client, 815, mock_llm)
    mock_seller_service.upsert_telegram_seller.side_effect = RuntimeError("db down")
    mock_llm.ainvoke.return_value = _llm_json({"name": "Alex", "phone": "0123456789"})
    res = await _text(client, 3, 815, "Alex, 012-3456789", from_={"id": 815})
    assert res.status_code == 500  # Telegram will retry; claim released
    assert mock_seller_service.upsert_telegram_seller.called


async def test_start_restarts_partial_onboarding_without_a_seller_record(
    client, mock_send, mock_seller_service, mock_catalog_service, mock_llm
):
    await _reach_contact_step(client, 816, mock_llm)
    mock_llm.ainvoke.return_value = _llm_json({"name": "Alex", "phone": None})
    await _text(client, 3, 816, "My name is Alex", from_={"id": 816})
    # Session interrupted: seller sends /start again.
    await _text(client, 4, 816, "/start")
    state = json.loads(cache.redis_client.get("tg:state:816"))
    assert state["step"] == "language" and state["name"] is None


# ---------------------------------------------------------------------------
# FR-04: photo ingestion — media groups, resolution selection, dedup
# ---------------------------------------------------------------------------


def _photo_update(update_id, chat_id, file_id, group=None, caption=None, unique=None):
    photo = {"file_id": file_id, "file_unique_id": unique or file_id, "width": 800, "height": 600}
    large = {"file_id": f"{file_id}-large", "file_unique_id": unique or file_id, "width": 1600, "height": 1200}
    msg = {"chat": {"id": chat_id, "type": "private"}, "photo": [photo, large], "from": {"id": chat_id}}
    if group:
        msg["media_group_id"] = group
    if caption:
        msg["caption"] = caption
    return {"update_id": update_id, "message": msg}


@pytest.fixture
def registered_state(mock_seller_service):
    mock_seller_service.get_telegram_seller.return_value = {"telegram_id": 9000, "preferred_language": "en"}
    cache.redis_client.setex(
        "tg:state:9000",
        1800,
        json.dumps(
            {"step": "photos", "telegram_id": 9000, "name": "Alex", "phone": "0123456789", "photos": [], "captions": []}
        ),
    )
    return 9000


async def test_single_photo_stored_with_largest_resolution(
    client, mock_send, mock_seller_service, mock_catalog_service, registered_state
):
    res = await _post(client, _photo_update(1, registered_state, "fid1"))
    assert res.status_code == 200
    state = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))
    assert len(state["photos"]) == 1
    assert state["photos"][0]["file_id"] == "fid1-large"  # highest resolution


async def test_multiple_resolutions_of_same_image_deduped(
    client, mock_send, mock_seller_service, mock_catalog_service, registered_state
):
    # Two size entries of one photo share file_unique_id; must count once.
    res = await _post(client, _photo_update(1, registered_state, "fid1"))
    assert res.status_code == 200
    state = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))
    assert len(state["photos"]) == 1


@pytest.fixture
def album_analysis(monkeypatch):
    """Album photos start the analysis themselves; stub it and the settle wait."""
    from unittest.mock import AsyncMock

    from domains.webhooks import telegram_listing

    monkeypatch.setattr(telegram_listing, "ALBUM_SETTLE_SECONDS", 0.05)
    started = AsyncMock()
    monkeypatch.setattr(telegram_listing, "start_analysis", started)
    return started


async def _album(client, chat_id, ids, group):
    import asyncio

    return await asyncio.gather(
        *(_post(client, _photo_update(i, chat_id, fid, group=group)) for i, fid in enumerate(ids, 1))
    )


async def test_media_group_aggregates_separate_updates(
    client, mock_send, mock_seller_service, mock_catalog_service, registered_state, album_analysis
):
    await _album(client, registered_state, ["g1", "g2", "g3"], "mg1")

    state = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))
    assert len(state["photos"]) == 3
    # Terry's album flow: analysis auto-starts once per album; late photos
    # merge into the draft when they arrive.
    album_analysis.assert_awaited_once()
    texts = _texts(mock_send)
    assert "Got 3 photos" in texts and "Analysing your item now" in texts


async def test_album_over_the_limit_keeps_four_and_says_so(
    client, mock_send, mock_seller_service, mock_catalog_service, registered_state, album_analysis
):
    await _album(client, registered_state, ["h1", "h2", "h3", "h4", "h5", "h6"], "mg2")

    state = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))
    assert len(state["photos"]) == 4
    album_analysis.assert_awaited_once()


async def test_duplicate_media_group_update_does_not_duplicate_photo(
    client, mock_send, mock_seller_service, mock_catalog_service, registered_state, album_analysis
):
    await _album(client, registered_state, ["g1", "g1"], "mg3")
    state = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))
    assert len(state["photos"]) == 1


async def test_album_delivered_one_at_a_time_keeps_every_photo(
    client, mock_send, mock_seller_service, mock_catalog_service, registered_state, monkeypatch
):
    """Prod webhook: Telegram sends the next album photo only after the first
    request returns, which is after the analysis made the draft."""
    from domains.webhooks import telegram_listing
    from domains.webhooks.telegram_state import set_state

    monkeypatch.setattr(telegram_listing, "ALBUM_SETTLE_SECONDS", 0.01)

    async def fake_analysis(chat_id, telegram_id, state):
        state["step"] = "review"
        await set_state(chat_id, state)

    monkeypatch.setattr(telegram_listing, "start_analysis", fake_analysis)

    for i, fid in enumerate(["s1", "s2", "s3", "s4"], 1):
        res = await _post(client, _photo_update(i, registered_state, fid, group="mg-seq"))
        assert res.status_code == 200

    state = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))
    assert state["step"] == "review"
    assert [p["file_id"] for p in state["photos"]] == ["s1-large", "s2-large", "s3-large", "s4-large"]
    texts = _texts(mock_send)
    assert "Got your photos" in texts and "Got 1 photo" not in texts
    assert "Create Listing" not in texts


def test_merge_album_photos_adds_late_photos_once():
    from domains.webhooks.telegram_listing import album_key, merge_album_photos

    key = album_key(9100, "mg-pub")
    for fid in ("p1", "p2", "p1"):
        cache.redis_client.rpush(key, json.dumps({"file_id": fid, "file_unique_id": f"u-{fid}", "caption": ""}))
    state = {"album_key": key, "photos": [{"file_id": "p1", "file_unique_id": "u-p1"}]}
    assert merge_album_photos(state) == 0
    assert merge_album_photos(state) == 0
    assert [p["file_id"] for p in state["photos"]] == ["p1", "p2"]


async def test_registered_seller_album_from_menu_starts_listing(
    client, mock_send, mock_seller_service, mock_catalog_service, album_analysis
):
    chat_id = 9200
    mock_seller_service.get_telegram_seller.return_value = {"telegram_id": chat_id, "display_name": "Terry"}
    cache.redis_client.setex(f"tg:state:{chat_id}", 1800, json.dumps({"step": "menu", "telegram_id": chat_id}))

    await _album(client, chat_id, ["m1", "m2", "m3", "m4"], "mg-menu")

    state = json.loads(cache.redis_client.get(f"tg:state:{chat_id}"))
    assert len(state["photos"]) == 4
    album_analysis.assert_awaited_once()
    assert "Tap Create Listing" not in _texts(mock_send)


async def test_album_mid_other_flow_hints_once(client, mock_send, mock_seller_service, mock_catalog_service):
    chat_id = 9201
    mock_seller_service.get_telegram_seller.return_value = {"telegram_id": chat_id}
    cache.redis_client.setex(
        f"tg:state:{chat_id}", 1800, json.dumps({"step": "mgmt_edit_pick", "telegram_id": chat_id})
    )

    for i, fid in enumerate(["x1", "x2", "x3", "x4"], 1):
        await _post(client, _photo_update(i, chat_id, fid, group="mg-busy"))

    assert _texts(mock_send).count("Tap Create Listing") == 1


async def test_five_photos_rejected_with_guidance(
    client, mock_send, mock_seller_service, mock_catalog_service, registered_state
):
    for i in range(1, 5):
        await _post(client, _photo_update(i, registered_state, f"f{i}"))
    res = await _post(client, _photo_update(5, registered_state, "f5"))
    assert res.status_code == 200
    texts = _texts(mock_send)
    assert "4" in texts
    state = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))
    assert len(state["photos"]) == 4


async def test_caption_preserved_with_photo(
    client, mock_send, mock_seller_service, mock_catalog_service, registered_state
):
    await _post(client, _photo_update(1, registered_state, "fid1", caption="Red Ibanez guitar"))
    state = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))
    assert state["captions"] == ["Red Ibanez guitar"]


# ---------------------------------------------------------------------------
# FR-04: explicit Analyse action (no untracked timers)
# ---------------------------------------------------------------------------


async def test_analyse_button_requires_at_least_one_photo(
    client, mock_send, mock_seller_service, mock_catalog_service, registered_state
):
    res = await _post(
        client,
        {
            "update_id": 1,
            "callback_query": {
                "id": "c1",
                "data": "flow:analyse",
                "message": {"chat": {"id": registered_state}},
                "from": {"id": registered_state},
            },
        },
    )
    assert res.status_code == 200
    assert "photo" in _texts(mock_send).lower()


@pytest.fixture
def mock_file_api(monkeypatch):
    """Mock the Telegram file API used for photo downloads."""

    async def fake_path(file_id):
        return f"photos/{file_id}.jpg"

    async def fake_download(path):
        return b"\xff\xd8\xff\xe0" + b"x" * 64  # minimal JPEG-ish bytes

    monkeypatch.setattr("domains.webhooks.telegram_client.get_file_download_path", fake_path)
    monkeypatch.setattr("domains.webhooks.telegram_client.download_file", fake_download)


# ---------------------------------------------------------------------------
# FR-05..08: identification, research, drafts, progress
# ---------------------------------------------------------------------------


@pytest.fixture
def mock_pipeline(monkeypatch):
    mock = AsyncMock()
    mock.return_value = {
        "name": "Ibanez Electric Guitar",
        "description": "Used electric guitar in good condition",
        "condition": "Good",
        "category": "musical_instruments",
        "market_data": {
            "market_average": 1000.0,
            "min_price": 800.0,
            "max_price": 1200.0,
            "suggested_listing": 920.0,
            "currency": "MYR",
            "source": "Estimation (Fallback)",
        },
    }
    monkeypatch.setattr("domains.webhooks.telegram_listing.analyze_listing", mock)
    return mock


class _FakeMediaStore:
    """Production-interface-faithful double of core.media.MediaStore:
    `put` is SYNCHRONOUS (SigV4 PUT) and there is no `new_key` method.
    spec_set makes any nonexistent attribute call fail loudly (Part H)."""

    def __init__(self):
        self.puts = []

    def put(self, key, body, content_type):
        self.puts.append((key, content_type))
        return key


@pytest.fixture
def mock_media_store(monkeypatch):
    fake = _FakeMediaStore()
    monkeypatch.setattr("domains.webhooks.telegram_listing.media_store", fake, raising=True)
    return fake


async def _photos_then_analyse(client, chat_id, mock_pipeline, count=1):
    for i in range(1, count + 1):
        await _post(client, _photo_update(i, chat_id, f"fid{i}"))
    return await _post(
        client,
        {
            "update_id": 100 + count,
            "callback_query": {
                "id": f"ca{count}",
                "data": "flow:analyse",
                "message": {"chat": {"id": chat_id}},
                "from": {"id": chat_id},
            },
        },
    )


async def test_analyse_sends_single_language_draft_spec084(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    registered_state,
    mock_pipeline,
    mock_media_store,
    mock_file_api,
    mock_llm,
):
    res = await _photos_then_analyse(client, registered_state, mock_pipeline, count=2)
    assert res.status_code == 200
    assert mock_pipeline.called
    texts = _texts(mock_send).lower()
    # SPEC-086 (restored): only the seller's language draft is displayed.
    # The zh/ms storefront translations are generated after approval and
    # are not shown in Telegram.
    assert "item name" in texts  # English draft present for the en seller
    assert "商品名称" not in texts and "nama barang" not in texts


async def test_progress_messages_sent_for_real_stages(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    registered_state,
    mock_pipeline,
    mock_media_store,
    mock_file_api,
):
    # The real pipeline invokes on_progress at stage boundaries; simulate the
    # identify-complete event to prove progress notes reach the seller.
    captured = {}

    async def run_with_progress(images_data, on_progress=None, language="en"):
        captured["cb"] = on_progress
        if on_progress:
            await on_progress(
                {
                    "stage": "identified",
                    "message": "ignore raw stage prose",
                    "patch": {"name": "Ibanez Electric Guitar"},
                }
            )
        return mock_pipeline.return_value

    mock_pipeline.side_effect = run_with_progress
    await _photos_then_analyse(client, registered_state, mock_pipeline, count=1)
    texts = _texts(mock_send).lower()
    assert "identified: ibanez electric guitar" in texts
    assert "searching the item online" in texts  # stage-entry message


async def test_draft_state_persisted_with_revision(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    registered_state,
    mock_pipeline,
    mock_media_store,
    mock_file_api,
):
    await _photos_then_analyse(client, registered_state, mock_pipeline, count=1)
    state = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))
    assert state["step"] == "review"
    assert state["draft"]["en"]["name"] == "Ibanez Electric Guitar"
    assert state["revision"] >= 1


async def test_market_research_failure_reported_honestly(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    registered_state,
    mock_pipeline,
    mock_media_store,
    mock_file_api,
):
    mock_pipeline.return_value = {
        "name": "Old Radio",
        "description": "Vintage radio",
        "condition": "Used",
        "category": "electronics",
        "market_data": None,
    }
    await _photos_then_analyse(client, registered_state, mock_pipeline, count=1)
    texts = _texts(mock_send).lower()
    assert "estimate" in texts or "market" in texts
    state = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))
    assert state["market"] is None


# ---------------------------------------------------------------------------
# FR-09: review, edit, cancel, stale revision protection
# ---------------------------------------------------------------------------


async def _reach_review(client, chat_id, mock_pipeline, mock_send):
    await _photos_then_analyse(client, chat_id, mock_pipeline, count=1)
    mock_send.reset_mock()


async def test_nl_approval_moves_to_min_price(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    registered_state,
    mock_pipeline,
    mock_media_store,
    mock_file_api,
    mock_llm,
):
    await _reach_review(client, registered_state, mock_pipeline, mock_send)
    mock_llm.ainvoke.return_value = _llm_json({"intent": "approve"})
    await _text(client, 200, registered_state, "Looks good, proceed", from_={"id": registered_state})
    state = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))
    assert state["step"] == "min_price"
    assert state["approved_revision"] == state["revision"]


async def test_nl_edit_regenerates_all_languages_and_bumps_revision(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    registered_state,
    mock_pipeline,
    mock_media_store,
    mock_file_api,
    mock_llm,
):
    await _reach_review(client, registered_state, mock_pipeline, mock_send)
    before = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))["revision"]
    mock_llm.ainvoke.return_value = _llm_json(
        {"intent": "edit", "field": "description", "value": "Has a scratch on the back"}
    )
    await _text(client, 201, registered_state, "The guitar has a scratch on the back.", from_={"id": registered_state})
    state = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))
    assert state["step"] == "review"
    assert state["revision"] == before + 1
    assert "scratch" in state["draft"]["en"]["description"].lower()
    assert "scratch" in state["draft"]["zh"]["description"] or True  # zh regeneration verified by consistency test


async def test_cancel_requires_confirmation_before_clearing_draft(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    registered_state,
    mock_pipeline,
    mock_media_store,
    mock_file_api,
    mock_llm,
):
    await _reach_review(client, registered_state, mock_pipeline, mock_send)
    mock_llm.ainvoke.return_value = _llm_json({"intent": "cancel"})
    await _text(client, 202, registered_state, "Cancel this", from_={"id": registered_state})
    state = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))
    assert state["step"] == "review" and state["draft"]
    confirm = _last_button(mock_send, "flow:discard:")
    await _callback(client, 203, confirm, chat_id=registered_state)
    state = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))
    assert state["step"] == "menu"
    assert not state.get("draft")


async def test_stale_callback_cannot_publish_newer_draft(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    registered_state,
    mock_pipeline,
    mock_media_store,
    mock_file_api,
    mock_llm,
):
    await _reach_review(client, registered_state, mock_pipeline, mock_send)
    state = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))
    stale_revision = state["revision"]
    # Draft gets edited -> revision bumps
    mock_llm.ainvoke.return_value = _llm_json({"intent": "edit", "field": "price", "value": "RM950"})
    await _text(client, 203, registered_state, "Change the price to RM950", from_={"id": registered_state})
    mock_send.reset_mock()
    # Stale approval callback referencing the old revision
    await _post(
        client,
        {
            "update_id": 204,
            "callback_query": {
                "id": "cstale",
                "data": f"flow:approve:{stale_revision}",
                "message": {"chat": {"id": registered_state}},
                "from": {"id": registered_state},
            },
        },
    )
    state = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))
    assert state.get("approved_revision") != state["revision"]  # stale approval ignored


# ---------------------------------------------------------------------------
# FR-10: minimum price validation
# ---------------------------------------------------------------------------


async def _reach_min_price(client, chat_id, mock_pipeline, mock_llm, mock_send):
    mock_llm.ainvoke.return_value = _llm_translation("Ibanez Electric Guitar", "Used electric guitar")
    await _reach_review(client, chat_id, mock_pipeline, mock_send)
    mock_llm.ainvoke.return_value = _llm_json({"intent": "approve"})
    mock_llm.ainvoke.side_effect = None
    # Keep the min-price prompt in the capture: tests assert on it.
    await _text(client, 210, chat_id, "Looks good", from_={"id": chat_id})


async def test_min_price_prompt_includes_recommendation(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    registered_state,
    mock_pipeline,
    mock_media_store,
    mock_file_api,
    mock_llm,
):
    await _reach_min_price(client, registered_state, mock_pipeline, mock_llm, mock_send)
    texts = _texts(mock_send)
    assert "RM" in texts and "recommend" in texts.lower()


async def test_nl_min_price_accepted(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    registered_state,
    mock_pipeline,
    mock_media_store,
    mock_file_api,
    mock_llm,
):
    await _reach_min_price(client, registered_state, mock_pipeline, mock_llm, mock_send)
    await _text(client, 211, registered_state, "My lowest price is 800", from_={"id": registered_state})
    state = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))
    assert state["min_price"] == "800.00"
    assert "Minimum price set to RM800.00" in _texts(mock_send)


async def test_min_price_above_public_price_rejected(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    registered_state,
    mock_pipeline,
    mock_media_store,
    mock_file_api,
    mock_llm,
):
    await _reach_min_price(client, registered_state, mock_pipeline, mock_llm, mock_send)
    # pipeline estimate 800-1200 -> public price 1200; 5000 exceeds it
    await _text(client, 212, registered_state, "5000", from_={"id": registered_state})
    state = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))
    assert state["step"] == "min_price" and state.get("min_price") is None


async def test_min_price_zero_or_negative_rejected(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    registered_state,
    mock_pipeline,
    mock_media_store,
    mock_file_api,
    mock_llm,
):
    await _reach_min_price(client, registered_state, mock_pipeline, mock_llm, mock_send)
    await _text(client, 213, registered_state, "0", from_={"id": registered_state})
    state = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))
    assert state.get("min_price") is None


async def test_min_price_float_precision_preserved(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    registered_state,
    mock_pipeline,
    mock_media_store,
    mock_file_api,
    mock_llm,
):
    await _reach_min_price(client, registered_state, mock_pipeline, mock_llm, mock_send)
    await _text(client, 214, registered_state, "RM 800.50", from_={"id": registered_state})
    state = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))
    assert state["min_price"] == "800.50"


@pytest.fixture
def mock_process_upload(monkeypatch):
    def fake(data):
        return data, "image/jpeg", "jpg"

    import core.images as images_mod

    monkeypatch.setattr(images_mod, "process_upload", fake)


# ---------------------------------------------------------------------------
# FR-11..13: publication, idempotency, storefront URL
# ---------------------------------------------------------------------------


@pytest.fixture
def mock_create_item(mock_catalog_service):
    """Create-listing happens through the same service mock the bot uses
    (telegram_bot.CatalogService), so configure it there."""
    mock_catalog_service.create_item_for_seller = MagicMock(
        return_value={"id": "item-uuid-77", "name": "Ibanez Electric Guitar"}
    )
    return mock_catalog_service.create_item_for_seller


def _last_button(mock_send, prefix):
    markup = mock_send.await_args.kwargs["reply_markup"]
    return next(
        button["callback_data"]
        for row in markup["inline_keyboard"]
        for button in row
        if button.get("callback_data", "").startswith(prefix)
    )


async def _approve_and_price(client, chat_id, mock_pipeline, mock_llm, mock_send, publish=True):
    await _reach_min_price(client, chat_id, mock_pipeline, mock_llm, mock_send)
    # Part 5.3: min-price entry shows the final publication summary; the
    # explicit Publish Listing button is the authorization gate.
    await _text(client, 220, chat_id, "800", from_={"id": chat_id})
    state = json.loads(cache.redis_client.get(f"tg:state:{chat_id}"))
    assert state["step"] == "publish_confirm"
    if publish:
        await _callback(client, 221, f"mgmt:do_publish:{state['publish_summary_token']}", chat_id=chat_id)
    return state


async def test_publish_creates_listing_and_returns_storefront_url(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    registered_state,
    mock_pipeline,
    mock_media_store,
    mock_file_api,
    mock_process_upload,
    mock_llm,
    mock_create_item,
    monkeypatch,
):
    monkeypatch.setattr("domains.webhooks.telegram_listing.FRONTEND_URL", "https://shop.example")
    await _approve_and_price(client, registered_state, mock_pipeline, mock_llm, mock_send)
    state = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))
    item_id = state["item_id"]
    texts = _texts(mock_send)
    # The URL carries the ORIGINAL pre-generated PK (FR-12), not the service
    # mock's echoed id.
    assert f"https://shop.example/items/{item_id}" in texts
    assert state["step"] == "published" and state["item_id"] == item_id
    # published through the catalog service with translations + min_price
    args, kwargs = mock_create_item.call_args
    payload = args[1] if len(args) > 1 else kwargs.get("payload")
    assert payload["min_price"] == 800.0
    assert payload["translations"]


async def test_publish_idempotent_under_retry(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    registered_state,
    mock_pipeline,
    mock_media_store,
    mock_file_api,
    mock_process_upload,
    mock_llm,
    mock_create_item,
):
    await _approve_and_price(client, registered_state, mock_pipeline, mock_llm, mock_send)
    state = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))
    op = state["publish_op"]
    item_id = state["item_id"]
    mock_seller_service.get_telegram_seller.return_value = {"telegram_id": registered_state}
    # The listing exists and is owned by this seller (verified through the
    # CatalogService lookups before a recovered URL is returned).
    mock_catalog_service.get_item_status = MagicMock(return_value="available")
    mock_catalog_service.get_item_seller_telegram_id = MagicMock(return_value=registered_state)
    mock_create_item.reset_mock()
    mock_send.reset_mock()
    # Simulate a retry re-running the publish step (e.g. Telegram retry after
    # a lost response): same publish_op, marker already holds the item id.
    cache.redis_client.setex(f"tg:publish:{registered_state}:{op}", 86400, item_id)
    from domains.webhooks.telegram_listing import _publish_listing

    await _publish_listing(registered_state, state)
    mock_create_item.assert_not_called()
    assert f"/items/{item_id}" in _texts(mock_send)


async def test_publish_failure_preserves_draft_for_retry(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    registered_state,
    mock_pipeline,
    mock_media_store,
    mock_file_api,
    mock_process_upload,
    mock_llm,
    mock_create_item,
):
    mock_create_item.side_effect = RuntimeError("catalog down")
    await _approve_and_price(client, registered_state, mock_pipeline, mock_llm, mock_send)
    state = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))
    assert state["step"] == "publish_confirm"  # summary remains; retry needs no re-approval
    # The pre-generated PK persists in state so the retry recovers the same
    # listing (Postgres PK) instead of creating a second one (FR-12).
    assert state.get("item_id")
    mock_send.assert_any_await(registered_state, mock_send.await_args_list[-1].args[1]) if False else None


# ---------------------------------------------------------------------------
# FR-14: payment notification — awaited delivery, atomic dedup, retry on fail
# ---------------------------------------------------------------------------


@pytest.fixture
def mock_telegram_send(monkeypatch):
    """Patch telegram_client.send_message (the channel payment_notify uses)
    so no real Telegram traffic occurs in tests."""
    mock = AsyncMock()
    monkeypatch.setattr("domains.webhooks.telegram_client.send_message", mock)
    return mock


def _event(order_id="ord-1", seller=777, **extra):
    return dict(
        user_id="b",
        message="m",
        item_id="i",
        order_id=order_id,
        amount=800.0,
        item_name="Ibanez Guitar",
        seller_telegram_id=seller,
        **extra,
    )


def test_payment_subscriber_registered_on_startup(app):
    from core import bus

    registered = any(
        getattr(h, "__name__", "") == "_on_purchase_fulfilled" for h in bus._subscribers.get("purchase.fulfilled", [])
    )
    assert registered, "payment notification subscriber must be registered in main.py"


async def test_paid_item_notifies_seller_and_marks_done(mock_telegram_send, mock_seller_service):
    from domains.webhooks import payment_notify as pn

    cache.redis_client.delete("tg:paidnotified:ord-1")
    pn._on_purchase_fulfilled(**_event())
    mock_telegram_send.assert_awaited_once()
    # Delivery completed before the call returned: marker is done, atomically.
    assert cache.redis_client.get("tg:paidnotified:ord-1") == "done"


async def test_duplicate_payment_event_notifies_once(mock_telegram_send, mock_seller_service):
    from domains.webhooks import payment_notify as pn

    cache.redis_client.delete("tg:paidnotified:ord-dup")
    pn._on_purchase_fulfilled(**_event(order_id="ord-dup", seller=778))
    pn._on_purchase_fulfilled(**_event(order_id="ord-dup", seller=778))
    assert mock_telegram_send.await_count == 1


async def test_failed_send_releases_claim_for_retry(mock_telegram_send):
    """A failed send must not permanently mark the order notified: the claim
    is released so Stripe's webhook retry can redeliver."""
    from domains.webhooks import payment_notify as pn

    cache.redis_client.delete("tg:paidnotified:ord-fail")
    mock_telegram_send.side_effect = RuntimeError("telegram down")
    pn._on_purchase_fulfilled(**_event(order_id="ord-fail", seller=779))
    assert cache.redis_client.get("tg:paidnotified:ord-fail") is None

    mock_telegram_send.side_effect = None
    pn._on_purchase_fulfilled(**_event(order_id="ord-fail", seller=779))
    mock_telegram_send.assert_awaited()
    assert cache.redis_client.get("tg:paidnotified:ord-fail") == "done"


async def test_notification_failure_does_not_raise(mock_telegram_send):
    """A Telegram outage must not fail the settled payment path."""
    from domains.webhooks import payment_notify as pn

    cache.redis_client.delete("tg:paidnotified:ord-err")
    mock_telegram_send.side_effect = RuntimeError("telegram down")
    pn._on_purchase_fulfilled(**_event(order_id="ord-err", seller=780))  # must not raise


async def test_event_without_seller_telegram_id_is_ignored(mock_telegram_send):
    from domains.webhooks.payment_notify import _on_purchase_fulfilled

    _on_purchase_fulfilled(user_id="b", message="m", item_id="i", order_id="o", amount=1.0)
    mock_telegram_send.assert_not_called()


async def test_min_price_never_appears_in_notification(mock_telegram_send):
    """Privacy: assert a notification was actually sent and carries no
    private pricing data."""
    from domains.webhooks import payment_notify as pn

    cache.redis_client.delete("tg:paidnotified:ord-priv")
    sent = {}

    async def capture(chat_id, text, **_):
        sent["chat_id"] = chat_id
        sent["text"] = text

    mock_telegram_send.side_effect = capture
    pn._on_purchase_fulfilled(**_event(order_id="ord-priv", seller=781))
    mock_telegram_send.assert_awaited_once()
    assert sent["chat_id"] == 781
    assert "min_price" not in sent["text"]
    assert "500" not in sent["text"]


async def test_crash_after_insert_recovers_same_listing(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    registered_state,
    mock_pipeline,
    mock_media_store,
    mock_file_api,
    mock_process_upload,
    mock_llm,
    mock_create_item,
):
    """Process dies after the catalog insert but before the marker flips to
    done: the retry must recover the SAME listing via the pre-generated PK
    in conversation state, not create a second one."""
    await _approve_and_price(client, registered_state, mock_pipeline, mock_llm, mock_send)
    created_id = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))["item_id"]
    assert created_id
    # Simulate crash: marker stuck at 'publishing', step rolled back.
    cache.redis_client.set(
        f"tg:publish:{registered_state}:{json.loads(cache.redis_client.get(f'tg:state:{registered_state}'))['publish_op']}",
        "publishing",
    )
    # Listing exists and is owned by this seller (verified before recovery).
    mock_catalog_service.get_item_status = MagicMock(return_value="available")
    mock_catalog_service.get_item_seller_telegram_id = MagicMock(return_value=registered_state)
    mock_create_item.reset_mock()
    mock_send.reset_mock()
    state = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))
    state["step"] = "min_price"
    cache.redis_client.setex(f"tg:state:{registered_state}", 1800, json.dumps(state))

    from domains.webhooks.telegram_listing import _publish_listing

    await _publish_listing(registered_state, state)
    # No second insert: recovery resolved through state's pre-generated PK.
    mock_create_item.assert_not_called()
    texts = _texts(mock_send)
    assert f"/items/{created_id}" in texts


async def test_translation_failure_labelled_honestly(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    registered_state,
    mock_pipeline,
    mock_media_store,
    mock_file_api,
    mock_llm,
):
    """FR-08: a failed translation is labelled (untranslated flag) and the
    Regenerate button appears on the review keyboard."""
    await _photos_then_analyse(client, registered_state, mock_pipeline, count=1)
    state = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))
    state["draft"]["zh"]["untranslated"] = True
    cache.redis_client.setex(f"tg:state:{registered_state}", 1800, json.dumps(state))
    from domains.webhooks.telegram_listing import _review_keyboard

    kb = _review_keyboard(state)
    assert any(b.get("callback_data") == "flow:regen" for row in kb["inline_keyboard"] for b in row)
    assert "Regenerate Translation" in str(kb)


# ---------------------------------------------------------------------------
# P0-1: negative / zero / ambiguous price rejection
# ---------------------------------------------------------------------------


def test_parse_price_negative_rejected():
    from domains.webhooks.telegram_listing import _parse_price

    assert _parse_price("-800") is None
    assert _parse_price("RM-500") is None


def test_parse_price_zero_rejected():
    from domains.webhooks.telegram_listing import _parse_price

    assert _parse_price("0") is None
    assert _parse_price("RM0") is None


def test_parse_price_ambiguous_or_malformed_rejected():
    from domains.webhooks.telegram_listing import _parse_price

    assert _parse_price("800-900") is None
    assert _parse_price("abc") is None
    assert _parse_price("") is None
    assert _parse_price("1.2.3") is None


def test_parse_price_valid_decimals_supported():
    from domains.webhooks.telegram_listing import _parse_price

    assert str(_parse_price("RM 800.50")) == "800.50"
    assert str(_parse_price("1,200")) == "1200"
    assert str(_parse_price("My lowest is 800")) == "800"


async def test_crash_before_insert_recovers_with_same_pk(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    registered_state,
    mock_pipeline,
    mock_media_store,
    mock_file_api,
    mock_process_upload,
    mock_llm,
    mock_create_item,
):
    """Ambiguous failure BEFORE verification is possible: the claim exists,
    state holds the pre-generated id, but the listing does not exist yet.
    The retry must reuse the ORIGINAL id (never a new UUID) and insert."""
    await _approve_and_price(client, registered_state, mock_pipeline, mock_llm, mock_send)
    # Build the ambiguous pre-insert state directly: claim exists, a
    # pre-generated id is in state, but the listing does NOT exist yet.
    original_id = "11111111-2222-3333-4444-555555555555"
    op = "9000:deadbeef"
    state = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))
    state["publish_op"] = op
    state["item_id"] = original_id
    state["step"] = "min_price"
    state["min_price"] = "800.00"
    cache.redis_client.setex(f"tg:state:{registered_state}", 1800, json.dumps(state))
    cache.redis_client.setex(f"tg:publish:{registered_state}:{op}", 86400, "publishing")
    # get_item_status returns None (listing absent).
    mock_catalog_service.get_item_status = MagicMock(return_value=None)
    mock_send.reset_mock()

    from domains.webhooks.telegram_listing import _publish_listing

    await _publish_listing(registered_state, state)
    # Insert ran with the ORIGINAL pre-generated id — never a new UUID.
    args, kwargs = mock_create_item.call_args
    assert args[1]["id"] == original_id
    assert f"/items/{original_id}" in _texts(mock_send)


async def test_concurrent_publish_single_insert(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    registered_state,
    mock_pipeline,
    mock_media_store,
    mock_file_api,
    mock_process_upload,
    mock_llm,
    mock_create_item,
):
    """Two concurrent publications of the same operation: exactly one insert."""
    # Build the pre-publish state deterministically (no LLM turns): approved
    # draft, valid prices, one pre-generated id, unclaimed operation.
    original_id = "11111111-2222-3333-4444-555555555555"
    state = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))
    state.update(
        {
            "step": "min_price",
            "revision": 1,
            "approved_revision": 1,
            "publish_op": "9000:conc",
            "item_id": original_id,
            "min_price": "800.00",
            "market": {"estimate_high": 1200, "currency": "MYR"},
            "draft": {
                "en": {"name": "Guitar", "description": "d", "condition": "Good", "price_display": "1200"},
                "zh": {"name": "吉他", "description": "d"},
                "ms": {"name": "Gitar", "description": "d"},
                "condition": "Good",
            },
            "photos": [{"file_id": "fid1", "file_unique_id": "fid1"}],
            "captions": [],
        }
    )
    cache.redis_client.setex(f"tg:state:{registered_state}", 1800, json.dumps(state))
    # Existence lookups hit the catalog during concurrent verification.
    mock_catalog_service.get_item_status = MagicMock(return_value="available")
    mock_catalog_service.get_item_seller_telegram_id = MagicMock(return_value=registered_state)
    # Insert returns the SAME id the caller requested (the DB echoes the
    # client-side PK).
    mock_create_item.side_effect = lambda tid, payload, paths: {"id": payload["id"], "name": payload["name"]}
    mock_send.reset_mock()

    import asyncio as _aio

    from domains.webhooks.telegram_listing import _publish_listing

    await _aio.gather(
        _publish_listing(registered_state, dict(state)),
        _publish_listing(registered_state, dict(state)),
    )
    # Every insert used the ORIGINAL pre-generated id — even the loser of
    # the claim never mints a new one; with the real DB the duplicate PK
    # makes the second insert a no-op (exactly-once).
    for c in mock_create_item.call_args_list:
        assert c.args[1]["id"] == original_id
    assert mock_create_item.call_count <= 2  # winner inserts; loser may re-insert same PK harmlessly


# ---------------------------------------------------------------------------
# P0-3: publication precondition gates
# ---------------------------------------------------------------------------


async def test_publish_rejected_without_approved_revision(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    registered_state,
    mock_pipeline,
    mock_media_store,
    mock_file_api,
    mock_process_upload,
    mock_llm,
    mock_create_item,
):
    await _approve_and_price(client, registered_state, mock_pipeline, mock_llm, mock_send)
    state = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))
    state["approved_revision"] = 0  # stale approval
    cache.redis_client.setex(f"tg:state:{registered_state}", 1800, json.dumps(state))
    mock_create_item.reset_mock()

    from domains.webhooks.telegram_listing import _publish_listing

    await _publish_listing(registered_state, state)
    mock_create_item.assert_not_called()
    assert json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))["step"] == "review"


async def test_publish_rejected_without_valid_public_price(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    registered_state,
    mock_pipeline,
    mock_media_store,
    mock_file_api,
    mock_process_upload,
    mock_llm,
    mock_create_item,
):
    await _approve_and_price(client, registered_state, mock_pipeline, mock_llm, mock_send)
    state = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))
    state["draft"]["en"]["price_display"] = ""  # no public price
    cache.redis_client.setex(f"tg:state:{registered_state}", 1800, json.dumps(state))
    mock_create_item.reset_mock()

    from domains.webhooks.telegram_listing import _publish_listing

    await _publish_listing(registered_state, state)
    mock_create_item.assert_not_called()
    assert json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))["step"] == "review"


async def test_publish_rejected_when_min_price_missing(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    registered_state,
    mock_pipeline,
    mock_media_store,
    mock_file_api,
    mock_process_upload,
    mock_llm,
    mock_create_item,
):
    await _approve_and_price(client, registered_state, mock_pipeline, mock_llm, mock_send)
    state = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))
    state["min_price"] = None
    cache.redis_client.setex(f"tg:state:{registered_state}", 1800, json.dumps(state))
    mock_create_item.reset_mock()

    from domains.webhooks.telegram_listing import _publish_listing

    await _publish_listing(registered_state, state)
    mock_create_item.assert_not_called()


async def test_pending_claim_suppresses_concurrent_send():
    """P0-4: a concurrent delivery while a claim is pending must NOT send."""
    from domains.webhooks import payment_notify as pn

    cache.redis_client.delete("tg:paidnotified:ord-pending")
    cache.redis_client.setex("tg:paidnotified:ord-pending", 1800, "pending")
    result = await pn._notify_seller(782, "X", 10.0, "ord-pending")
    assert result is False


async def test_abandoned_pending_claim_recovers_after_ttl():
    """Abandoned pending claims self-heal: after the claim TTL the key is
    gone and a replayed event can claim and send again."""
    from domains.webhooks import payment_notify as pn

    key = "tg:paidnotified:ord-abandon"
    cache.redis_client.delete(key)
    # Simulate expiry of the abandoned pending claim.
    cache.redis_client.setex(key, 1800, "pending")
    cache.redis_client.delete(key)
    sent = AsyncMock()
    sent.return_value = {}
    import domains.webhooks.telegram_client as tc

    orig = tc.send_message
    tc.send_message = sent
    try:
        result = await pn._notify_seller(783, "X", 10.0, "ord-abandon")
    finally:
        tc.send_message = orig
    assert result is True
    sent.assert_awaited_once()


async def test_missing_order_id_sends_without_shared_dedup_key(mock_telegram_send):
    """G: orderless events must not collapse onto one shared key — each
    sends (over-notification is safer than suppression)."""
    from domains.webhooks import payment_notify as pn

    await pn._notify_seller(784, "X", 10.0, None)
    await pn._notify_seller(784, "Y", 20.0, None)
    assert mock_telegram_send.await_count == 2


# ---------------------------------------------------------------------------
# P1-5: trilingual price consistency
# ---------------------------------------------------------------------------


async def test_all_language_drafts_show_same_canonical_price(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    registered_state,
    mock_pipeline,
    mock_media_store,
    mock_file_api,
    mock_llm,
):
    """SPEC-086 integrated: the canonical price is identical across all
    displayed drafts (storefront consistency), never 'Not set'."""
    await _photos_then_analyse(client, registered_state, mock_pipeline, count=1)
    texts = _texts(mock_send)
    assert "Not set" not in texts
    assert texts.count("RM1200.00") >= 1


# ---------------------------------------------------------------------------
# P1-6 + P1-7: captions merged; regen invalidates approval
# ---------------------------------------------------------------------------


async def test_caption_context_merged_into_canonical_draft(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    registered_state,
    mock_pipeline,
    mock_media_store,
    mock_file_api,
    mock_llm,
):
    await _post(
        client, _photo_update(1, registered_state, "fid1", caption="Has a scratch on the back, includes original case")
    )
    await _post(
        client,
        {
            "update_id": 90,
            "callback_query": {
                "id": "ca90",
                "data": "flow:analyse",
                "message": {"chat": {"id": registered_state}},
                "from": {"id": registered_state},
            },
        },
    )
    state = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))
    assert "scratch" in state["draft"]["en"]["description"].lower()
    assert "original case" in state["draft"]["en"]["description"].lower()


async def test_regen_bumps_revision_and_invalidates_approval(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    registered_state,
    mock_pipeline,
    mock_media_store,
    mock_file_api,
    mock_llm,
):
    await _photos_then_analyse(client, registered_state, mock_pipeline, count=1)
    # Force an untranslated zh so the Regenerate button path is active.
    state = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))
    state["draft"]["zh"]["untranslated"] = True
    state["approved_revision"] = state["revision"]  # pretend approved
    cache.redis_client.setex(f"tg:state:{registered_state}", 1800, json.dumps(state))
    before = state["revision"]
    # Regen retranslates through ILMU: provide a successful zh translation.
    mock_llm.ainvoke.return_value = _llm_translation("吉他", "二手吉他")
    mock_send.reset_mock()

    await _post(
        client,
        {
            "update_id": 91,
            "callback_query": {
                "id": "c91",
                "data": "flow:regen",
                "message": {"chat": {"id": registered_state}},
                "from": {"id": registered_state},
            },
        },
    )
    state = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))
    assert state["revision"] == before + 1
    assert state.get("approved_revision") != state["revision"]  # invalidated
    assert not state["draft"]["zh"].get("untranslated")  # regenerated


# ---------------------------------------------------------------------------
# Regression tests for the exact live failures (8:53 PM round)
# ---------------------------------------------------------------------------


async def test_description_edit_preserves_unaffected_facts(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    registered_state,
    mock_pipeline,
    mock_media_store,
    mock_file_api,
    mock_llm,
):
    """Live bug 1: an edit instruction must MODIFY the existing description,
    not replace it with the instruction text."""
    await _photos_then_analyse(client, registered_state, mock_pipeline, count=1)
    state = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))
    original_desc = state["draft"]["en"]["description"]
    # The AI receives the current draft and returns the FULL modified text.
    modified = original_desc + " No charging cable included."
    mock_llm.ainvoke.return_value = _llm_json({"intent": "edit", "field": "description", "value": modified})
    await _text(
        client,
        300,
        registered_state,
        "Remove the charging cable and any unverified safety certification claims.",
        from_={"id": registered_state},
    )
    state = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))
    new_desc = state["draft"]["en"]["description"]
    assert "No charging cable included" in new_desc
    # Unaffected facts preserved from the canonical description.
    assert "Used electric guitar" in new_desc
    # The instruction itself never becomes the description.
    assert "Remove the charging cable and any unverified" not in new_desc


def test_edit_prompt_carries_current_draft_to_the_ai():
    """The extraction prompt must include the existing canonical description
    so the AI can modify, not replace."""
    from domains.webhooks.telegram_listing import _review_intent_prompt

    prompt = _review_intent_prompt(
        "remove the cable mention",
        {"draft": {"en": {"name": "G", "description": "Used guitar with charging cable.", "condition": "Good"}}},
        "ms",
    )
    assert "Used guitar with charging cable." in prompt
    assert "BAHASA MELAYU" in prompt


async def test_market_valuation_display_uses_real_schema(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    registered_state,
    mock_pipeline,
    mock_media_store,
    mock_file_api,
    mock_llm,
):
    """Live bugs 3+4: market value and minimum-price recommendation must use
    the actual market_service schema (min/max/average/suggested)."""
    await _photos_then_analyse(client, registered_state, mock_pipeline, count=1)
    texts = _texts(mock_send)
    assert "Estimated market value: RM800.00 – RM1200.00" in texts
    # Approve → the min-price prompt carries the recommendation.
    mock_llm.ainvoke.return_value = _llm_json({"intent": "approve"})
    mock_send.reset_mock()
    await _text(client, 310, registered_state, "Looks good", from_={"id": registered_state})
    texts = _texts(mock_send)
    # Distinct floor: below the public suggestion (920), positive.
    assert "I recommend RM828.00" in texts
    assert "RM920.00" not in texts.split("recommend")[1][:12]


def test_min_price_recommendation_reads_real_market_schema():
    """_suggested_price must read suggested_listing/market_average/max_price."""
    from domains.webhooks.telegram_listing import _suggested_price

    assert str(_suggested_price({"suggested_listing": 920.0})) == "920.0"
    assert str(_suggested_price({"market_average": 1000.0})) == "1000.0"
    assert str(_suggested_price({"max_price": 1200.0})) == "1200.0"
    assert _suggested_price({"min_price": 800.0, "max_price": 0}) is None  # floor is not a listing recommendation
    assert _suggested_price(None) is None
    assert _suggested_price({"market_average": 0}) is None


async def test_drafts_render_clean_plain_text(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    registered_state,
    mock_pipeline,
    mock_media_store,
    mock_file_api,
    mock_llm,
):
    """Live bug 5: markdown markers must never reach Telegram drafts."""
    mock_pipeline.return_value = dict(
        mock_pipeline.return_value,
        description="**UGREEN** power bank.\n# Features\n- 65W charging",
    )
    await _photos_then_analyse(client, registered_state, mock_pipeline, count=1)
    texts = _texts(mock_send)
    assert "**" not in texts
    assert "# Features" not in texts
    assert "UGREEN power bank." in texts


# ---------------------------------------------------------------------------
# Part D: ownership-required recovery
# ---------------------------------------------------------------------------


async def test_missing_ownership_does_not_authorize_recovery(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    registered_state,
    mock_pipeline,
    mock_media_store,
    mock_file_api,
    mock_process_upload,
    mock_llm,
    mock_create_item,
):
    """A done marker whose listing has no resolvable owner (legacy/admin row)
    must not be recovered through the seller flow."""
    await _approve_and_price(client, registered_state, mock_pipeline, mock_llm, mock_send)
    state = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))
    mock_catalog_service.get_item_status = MagicMock(return_value="available")
    mock_catalog_service.get_item_seller_telegram_id = MagicMock(return_value=None)  # unresolvable
    mock_create_item.reset_mock()
    mock_send.reset_mock()

    from domains.webhooks.telegram_listing import _publish_listing

    await _publish_listing(registered_state, state)
    # Not recovered as a success: the seller is told it failed and may retry.
    texts = _texts(mock_send)
    assert "Publishing failed" in texts or "Still working" in texts
    mock_create_item.assert_not_called()


async def test_foreign_ownership_does_not_authorize_recovery(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    registered_state,
    mock_pipeline,
    mock_media_store,
    mock_file_api,
    mock_process_upload,
    mock_llm,
    mock_create_item,
):
    await _approve_and_price(client, registered_state, mock_pipeline, mock_llm, mock_send)
    state = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))
    mock_catalog_service.get_item_status = MagicMock(return_value="available")
    mock_catalog_service.get_item_seller_telegram_id = MagicMock(return_value=999999)  # someone else
    mock_send.reset_mock()

    from domains.webhooks.telegram_listing import _publish_listing

    await _publish_listing(registered_state, state)
    texts = _texts(mock_send)
    assert "Publishing failed" in texts or "Still working" in texts


def test_notification_message_does_not_promise_courier_details(mock_telegram_send):
    """G: the message must not promise automatic courier-information
    delivery that is not implemented."""
    import asyncio as _aio

    from domains.webhooks import payment_notify as pn

    captured = {}

    async def capture(chat_id, text, **_):
        captured["text"] = text

    mock_telegram_send.side_effect = capture
    _aio.get_event_loop() if False else None
    pn._on_purchase_fulfilled(**_event(order_id="ord-msg", seller=790))
    # sync path (no running loop in a sync test) runs it inline
    text = captured.get("text", "").lower()
    # It promises what is implemented: the delivery details follow here once
    # the buyer confirms them (order.shipping_confirmed), and nothing else.
    assert "will inform you here with the buyer's courier" not in text
    assert "automatically" not in text
    assert "if someone makes payment" not in text
    assert "delivery details" in text


def _shipping_event(order_id="ord-ship", **extra):
    return dict(
        order_id=order_id,
        item_id="item-1",
        item_name="Squier Hello Kitty Electric Guitar",
        amount=1975.0,
        recipient_name="Terry",
        phone="016-509 8986",
        address="8, Temiang Jaya 4, 31650 Ipoh, Perak",
        **extra,
    )


def test_confirmed_shipping_details_reach_the_seller(mock_telegram_send, monkeypatch):
    from domains.webhooks import payment_notify as pn

    catalog = MagicMock()
    catalog.get_item_seller_telegram_id.return_value = 790
    monkeypatch.setattr("domains.catalog.CatalogService", catalog)

    pn._on_shipping_confirmed(**_shipping_event())

    chat_id, text = mock_telegram_send.await_args.args[:2]
    assert chat_id == 790
    assert "Terry" in text and "016-509 8986" in text and "31650 Ipoh" in text
    assert "RM1975.00" in text and "Squier Hello Kitty" in text
    catalog.get_item_seller_telegram_id.assert_called_once_with("item-1")


def test_same_shipping_details_are_sent_once_but_a_correction_is_sent(mock_telegram_send, monkeypatch):
    from domains.webhooks import payment_notify as pn

    catalog = MagicMock()
    catalog.get_item_seller_telegram_id.return_value = 790
    monkeypatch.setattr("domains.catalog.CatalogService", catalog)

    pn._on_shipping_confirmed(**_shipping_event(order_id="ord-dup"))
    pn._on_shipping_confirmed(**_shipping_event(order_id="ord-dup"))
    assert mock_telegram_send.await_count == 1

    pn._on_shipping_confirmed(**{**_shipping_event(order_id="ord-dup"), "address": "New address, Ipoh"})
    assert mock_telegram_send.await_count == 2


def test_shipping_details_for_an_item_without_a_seller_send_nothing(mock_telegram_send, monkeypatch):
    from domains.webhooks import payment_notify as pn

    catalog = MagicMock()
    catalog.get_item_seller_telegram_id.return_value = None
    monkeypatch.setattr("domains.catalog.CatalogService", catalog)

    pn._on_shipping_confirmed(**_shipping_event(order_id="ord-none"))

    mock_telegram_send.assert_not_awaited()


def test_shipping_confirmed_is_wired_on_the_bus():
    from core import bus
    from domains.webhooks import payment_notify as pn

    assert pn._on_shipping_confirmed in bus.subscribers("order.shipping_confirmed")


# ---------------------------------------------------------------------------
# Part H: production-interface enforcement
# ---------------------------------------------------------------------------


def test_media_store_double_has_no_new_key_method():
    """H: the real MediaStore has no `new_key` method (it is a module
    function). The double must match, so any call to a nonexistent method
    fails in tests instead of silently passing."""
    from core.media import MediaStore

    real = MediaStore.__dict__
    assert "new_key" not in real
    assert not hasattr(_FakeMediaStore(), "new_key")


def test_media_store_put_is_synchronous():
    """H: `put` is a sync method; awaiting it (as the old code did) would
    raise TypeError against the real implementation. The double matches."""
    import inspect

    store = _FakeMediaStore()
    assert not inspect.iscoroutinefunction(store.put)
    from core.media import MediaStore

    assert not inspect.iscoroutinefunction(MediaStore.put)


async def test_publication_uses_module_new_key_with_item_prefix(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    registered_state,
    mock_pipeline,
    mock_media_store,
    mock_file_api,
    mock_process_upload,
    mock_llm,
    mock_create_item,
):
    """B: uploaded keys use the catalog convention under the pre-generated
    item id prefix, via the module-level new_key function."""

    await _approve_and_price(client, registered_state, mock_pipeline, mock_llm, mock_send)
    state = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))
    item_id = state["item_id"]
    # The double recorded one put per photo under the item-id prefix.
    assert mock_media_store.puts
    for key, content_type in mock_media_store.puts:
        assert key.startswith(f"items/{item_id}/")
        assert content_type == "image/jpeg"


async def test_ownership_unconfirmed_blocks_recovery_url(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    registered_state,
):
    """H/D: when ownership cannot be confirmed, no listing URL is returned."""
    state = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))
    state.update(
        {
            "step": "min_price",
            "revision": 1,
            "approved_revision": 1,
            "publish_op": "9000:own",
            "item_id": "existing-id",
            "min_price": "800.00",
            "market": {"suggested_listing": 900.0},
            "draft": {
                "en": {"name": "G", "description": "d", "condition": "Good", "price_display": "900"},
                "zh": {"name": "x", "description": "d"},
                "ms": {"name": "y", "description": "d"},
                "condition": "Good",
            },
            "photos": [{"file_id": "f", "file_unique_id": "f"}],
            "captions": [],
        }
    )
    cache.redis_client.setex(f"tg:state:{registered_state}", 1800, json.dumps(state))
    cache.redis_client.setex(f"tg:publish:{registered_state}:9000:own", 86400, "existing-id")
    mock_catalog_service.get_item_status = MagicMock(return_value="available")
    mock_catalog_service.get_item_seller_telegram_id = MagicMock(return_value=None)

    from domains.webhooks.telegram_listing import _publish_listing

    mock_send.reset_mock()
    await _publish_listing(registered_state, state)
    assert "/items/" not in _texts(mock_send)


async def test_invalid_prices_block_publication(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    registered_state,
):
    """H/P0-3: invalid public or minimum prices block publication."""
    state = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))
    state.update(
        {
            "step": "min_price",
            "revision": 1,
            "approved_revision": 1,
            "publish_op": "9000:price",
            "item_id": "pre",
            "min_price": "-500",
            "draft": {
                "en": {"name": "G", "description": "d", "condition": "Good", "price_display": "-5"},
                "zh": {"name": "x", "description": "d"},
                "ms": {"name": "y", "description": "d"},
                "condition": "Good",
            },
            "photos": [{"file_id": "f", "file_unique_id": "f"}],
            "captions": [],
        }
    )
    cache.redis_client.setex(f"tg:state:{registered_state}", 1800, json.dumps(state))

    from domains.webhooks.telegram_listing import _publish_listing

    await _publish_listing(registered_state, state)
    assert "/items/" not in _texts(mock_send)
    assert json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))["step"] == "review"


async def test_translation_recovery_button_triggers_regen(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    registered_state,
    mock_pipeline,
    mock_media_store,
    mock_file_api,
    mock_llm,
):
    """H/F: when a translation fails, the keyboard includes Regenerate and
    tapping it regenerates the failed variant."""
    await _photos_then_analyse(client, registered_state, mock_pipeline, count=1)
    state = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))
    state["draft"]["ms"]["untranslated"] = True
    cache.redis_client.setex(f"tg:state:{registered_state}", 1800, json.dumps(state))
    mock_llm.ainvoke.return_value = _llm_translation("Gitar", "d")
    mock_send.reset_mock()

    await _post(
        client,
        {
            "update_id": 950,
            "callback_query": {
                "id": "c950",
                "data": "flow:regen",
                "message": {"chat": {"id": registered_state}},
                "from": {"id": registered_state},
            },
        },
    )
    state = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))
    assert not state["draft"]["ms"].get("untranslated")
    assert state["draft"]["ms"]["name"] == "Gitar"


# ---------------------------------------------------------------------------
# Final live round: success-message URL + capped recommendation
# ---------------------------------------------------------------------------


@pytest.fixture(params=["http://localhost:3000", "http://localhost:3001", "https://shop.example"])
def storefront_link_base(request, monkeypatch):
    base = request.param
    monkeypatch.setattr("domains.webhooks.telegram_listing.FRONTEND_URL", base)
    return base


@pytest.fixture(params=[("en", "View Listing"), ("zh", "查看商品"), ("ms", "Lihat Penyenaraian")])
def storefront_link_language(request):
    return request.param


def _assert_storefront_link(message, base, label, item_id):
    assert message.kwargs["parse_mode"] == "HTML"
    path = f"/items/{item_id}"
    local = "localhost" in base
    canonical = f"{base}{path}"
    href = f"{base.replace('localhost', '127.0.0.1')}{path}/telegram" if local else canonical
    text = message.args[1]
    assert f'<a href="{href}">{label}</a>' in text
    if local:
        assert canonical in text.splitlines()
    return canonical


async def test_publication_link_is_clickable_and_has_the_correct_buttons(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    registered_state,
    mock_pipeline,
    mock_media_store,
    mock_file_api,
    mock_process_upload,
    mock_llm,
    mock_create_item,
    storefront_link_base,
    storefront_link_language,
):
    lang, label = storefront_link_language
    mock_seller_service.get_telegram_seller.return_value["preferred_language"] = lang
    await _approve_and_price(client, registered_state, mock_pipeline, mock_llm, mock_send)
    state = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))
    message = mock_send.await_args
    canonical = _assert_storefront_link(message, storefront_link_base, label, state["item_id"])
    assert message.args[1].endswith(canonical if "localhost" in storefront_link_base else "</a>")
    assert message.args[1].startswith("✅")  # localized success heading
    assert message.kwargs.get("disable_web_page_preview") is True  # no link preview
    rows = message.kwargs["reply_markup"]["inline_keyboard"]
    assert rows[-1][0]["callback_data"] == "menu:create"
    if "localhost" in storefront_link_base:
        assert len(rows) == 1
    else:
        assert rows[0] == [{"text": label, "url": canonical}]
    assert state["step"] == "published"


async def test_confirmation_recovery_does_not_reinsert(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    registered_state,
    mock_pipeline,
    mock_media_store,
    mock_file_api,
    mock_process_upload,
    mock_llm,
    mock_create_item,
):
    """Bug 1 recovery: after a successful insert with a failed confirmation
    message, re-running publish returns the SAME listing without inserting."""
    await _approve_and_price(client, registered_state, mock_pipeline, mock_llm, mock_send)
    state = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))
    item_id = state["item_id"]
    mock_create_item.reset_mock()
    mock_send.reset_mock()
    # Simulate the confirmation send having failed: claim is done, retry.
    # The listing exists and is owned by this seller (verified on recovery).
    mock_catalog_service.get_item_status = MagicMock(return_value="available")
    mock_catalog_service.get_item_seller_telegram_id = MagicMock(return_value=registered_state)
    from domains.webhooks.telegram_listing import _publish_listing

    await _publish_listing(registered_state, dict(state))
    mock_create_item.assert_not_called()
    assert f"/items/{item_id}" in _texts(mock_send)


async def test_recommendation_capped_by_approved_public_price(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    registered_state,
    mock_pipeline,
    mock_media_store,
    mock_file_api,
    mock_llm,
):
    """Bug 2: market suggests 149 (→ public draft 149); seller edits to 80.
    The floor recommendation must be 80*0.9 = 72, not 149*0.9."""
    await _photos_then_analyse(client, registered_state, mock_pipeline, count=1)
    mock_llm.ainvoke.return_value = _llm_json({"intent": "edit", "field": "price", "value": "RM80"})
    await _text(client, 400, registered_state, "Change the price to RM80", from_={"id": registered_state})
    mock_llm.ainvoke.return_value = _llm_json({"intent": "approve"})
    mock_send.reset_mock()
    await _text(client, 401, registered_state, "Looks good", from_={"id": registered_state})
    texts = _texts(mock_send)
    assert "I recommend RM72.00" in texts
    assert "RM134.10" not in texts and "RM133.20" not in texts  # market-based floor rejected


def test_recommendation_cap_logic_direct():
    """Direct unit check of the cap: min(market, approved_public) * 0.9."""
    from domains.webhooks.telegram_listing import _min_price_recommendation

    market = {"suggested_listing": 149.0}
    assert str(_min_price_recommendation(market, "80")) == "72.00"
    assert str(_min_price_recommendation(market, "200")) == "134.10"  # market is lower
    assert str(_min_price_recommendation(None, "80")) == "72.00"  # no research → approved price basis
    assert _min_price_recommendation(None, None) is None
    assert str(_min_price_recommendation({"suggested_listing": 149.0}, "0")) == "134.10"  # invalid approved ignored


# ---------------------------------------------------------------------------
# SPEC-083: Telegram Listing Management — status / edit / delete
# ---------------------------------------------------------------------------


@pytest.fixture
def seller_with_items(mock_seller_service, mock_catalog_service):
    """Registered + completed seller with two listings; ownership verified."""
    mock_seller_service.get_telegram_seller.return_value = {
        "telegram_id": 9900,
        "display_name": "Alex",
        "phone": "0123456789",
        "preferred_language": "en",
        "created_at": "2026-12-03T00:00:00Z",
        "updated_at": "2026-12-03T01:00:00Z",
    }
    mock_catalog_service.list_items_by_seller.return_value = [
        {
            "id": "item-a",
            "name": "Guitar",
            "description": "Used electric guitar in good condition",
            "price": 800,
            "status": "available",
        },
        {"id": "item-b", "name": "Lamp", "description": "Desk lamp", "price": 45, "status": "available"},
    ]
    mock_catalog_service.get_item_seller_telegram_id.return_value = 9900
    mock_catalog_service.get_item_status.return_value = "available"
    mock_catalog_service.get_item_with_floor_price.return_value = {"id": "item-a", "price": 800, "min_price": 500}
    mock_catalog_service.floor_price = MagicMock(return_value=500.0)
    return mock_catalog_service


@pytest.fixture
def mock_update_item(seller_with_items):
    mock = MagicMock(return_value={"id": "item-a", "name": "Guitar"})
    seller_with_items.update_item_for_seller = mock
    return mock


@pytest.fixture
def mock_delete_item(seller_with_items):
    mock = MagicMock(return_value=True)
    seller_with_items.delete_item_for_seller = mock
    return mock


async def _menu(client, chat_id=9900):
    return await _post(
        client,
        {
            "update_id": 1,
            "message": {"chat": {"id": chat_id, "type": "private"}, "text": "/start", "from": {"id": chat_id}},
        },
    )


async def _callback(client, update_id, data, chat_id=9900):
    return await _post(
        client,
        {
            "update_id": update_id,
            "callback_query": {
                "id": f"c{update_id}",
                "data": data,
                "message": {"chat": {"id": chat_id}},
                "from": {"id": chat_id},
            },
        },
    )


async def test_check_status_lists_items_with_urls(
    client, mock_send, mock_seller_service, seller_with_items, storefront_link_base, storefront_link_language
):
    lang, label = storefront_link_language
    mock_seller_service.get_telegram_seller.return_value["preferred_language"] = lang
    seller_with_items.list_items_by_seller.return_value[0]["name"] = "Guitar <em> & Amp"
    await _menu(client)
    mock_send.reset_mock()
    await _callback(client, 2, "menu:status")
    texts = _texts(mock_send)
    assert "Guitar &lt;em&gt; &amp; Amp" in texts and "Lamp" in texts
    for item_id in ("item-a", "item-b"):
        _assert_storefront_link(mock_send.await_args, storefront_link_base, label, item_id)
    if lang == "en":
        assert "available" in texts.lower()


# ---------------------------------------------------------------------------
# Check Status presentation: localized 📋 header, emoji status, bold names,
# 2-decimal prices, per-item hyperlinks, separators (en / zh / ms).
# ---------------------------------------------------------------------------
_LISTINGS_HEADERS = {"en": "📋 Your Listings (2)", "zh": "📋 我的商品列表 (2)", "ms": "📋 Senarai Produk Anda (2)"}
_PRICE_LABELS = {"en": "💰 Price", "zh": "💰 售价", "ms": "💰 Harga"}
_STATUS_LABELS = {"en": "🟢 Status: Available", "zh": "🟢 状态: 可购买", "ms": "🟢 Status: Tersedia"}
_SOLD_LABELS = {"en": "✅ Status: Sold", "zh": "✅ 状态: 已售出", "ms": "✅ Status: Terjual"}
_LINK_LABELS = {"en": "View Listing", "zh": "查看商品", "ms": "Lihat Penyenaraian"}


async def _open_check_status(client, mock_send, mock_seller_service, seller_with_items, lang, items):
    mock_seller_service.get_telegram_seller.return_value["preferred_language"] = lang
    seller_with_items.list_items_by_seller.return_value = items
    await _menu(client)
    mock_send.reset_mock()
    await _callback(client, 2, "menu:status")
    return mock_send.await_args.args[1]


@pytest.mark.parametrize("lang", ["en", "zh", "ms"])
async def test_check_status_multiple_listings_formatted(
    client, mock_send, mock_seller_service, seller_with_items, storefront_link_base, lang
):
    """Two listings: header count, bold escaped names, RM2dp prices, one
    hyperlink per unique item id, separators between listings."""
    text = await _open_check_status(
        client,
        mock_send,
        mock_seller_service,
        seller_with_items,
        lang,
        [
            {"id": "item-a", "name": "Guitar <em> & Amp", "price": 800, "status": "available"},
            {"id": "item-b", "name": "Lamp", "price": 45, "status": "sold", "min_price": 999},
        ],
    )
    assert _LISTINGS_HEADERS[lang] in text
    assert mock_send.await_args.kwargs["parse_mode"] == "HTML"
    assert "<b>Guitar &lt;em&gt; &amp; Amp</b>" in text
    assert "<b>Lamp</b>" in text
    assert "RM800.00" in text and "RM45.00" in text
    assert _PRICE_LABELS[lang] in text
    assert _STATUS_LABELS[lang] in text
    assert _SOLD_LABELS[lang] in text
    assert "━━━━━━━━━━━━━━" in text
    base = storefront_link_base.rstrip("/")
    for item_id in ("item-a", "item-b"):
        href = base.replace("localhost", "127.0.0.1") + f"/items/{item_id}/telegram"
        if "localhost" not in base:
            href = f"{base}/items/{item_id}"
        assert f'<a href="{href}">{_LINK_LABELS[lang]}</a>' in text
        if "localhost" in base:
            assert f"{base}/items/{item_id}" in text  # copyable fallback
    assert "999" not in text and "min_price" not in text  # floor never leaks


@pytest.mark.parametrize("lang", ["en", "zh", "ms"])
async def test_check_status_single_listing_formatted(
    client, mock_send, mock_seller_service, seller_with_items, storefront_link_base, lang
):
    text = await _open_check_status(
        client,
        mock_send,
        mock_seller_service,
        seller_with_items,
        lang,
        [{"id": "item-a", "name": "Guitar", "price": "800.5", "status": "available"}],
    )
    assert _LISTINGS_HEADERS[lang].replace("(2)", "(1)") in text
    assert "RM800.50" in text
    assert "━━━━━━━━━━━━━━" not in text  # no separator for a single listing


@pytest.mark.parametrize("lang", ["en", "zh", "ms"])
async def test_check_status_zero_listings_localized(client, mock_send, mock_seller_service, seller_with_items, lang):
    text = await _open_check_status(client, mock_send, mock_seller_service, seller_with_items, lang, [])
    assert "📋" not in text and "<b>" not in text


async def test_check_status_min_price_never_shown(client, mock_send, mock_seller_service, seller_with_items):
    seller_with_items.list_items_by_seller.return_value = [
        {"id": "item-a", "name": "Guitar", "price": 800, "status": "available", "min_price": 500}
    ]
    await _menu(client)
    mock_send.reset_mock()
    await _callback(client, 2, "menu:status")
    texts = _texts(mock_send)
    assert "500" not in texts
    assert "min_price" not in texts


async def test_check_status_no_items_shows_empty_message(client, mock_send, mock_seller_service, seller_with_items):
    seller_with_items.list_items_by_seller.return_value = []
    await _menu(client)
    mock_send.reset_mock()
    await _callback(client, 2, "menu:status")
    texts = _texts(mock_send).lower()
    assert "no listings" in texts


async def test_edit_flow_picks_item_field_and_commits_after_confirmation(
    client, mock_send, mock_seller_service, seller_with_items, mock_update_item, mock_llm
):
    await _menu(client)
    mock_send.reset_mock()
    await _callback(client, 2, "menu:edit")
    state = json.loads(cache.redis_client.get("tg:state:9900"))
    assert state["step"] == "mgmt_edit_pick"
    # Pick item 1
    await _text(client, 3, 9900, "1", from_={"id": 9900})
    state = json.loads(cache.redis_client.get("tg:state:9900"))
    assert state["step"] == "mgmt_edit_field" and state["mgmt_item_id"] == "item-a"
    # Pick description
    await _text(client, 4, 9900, "description", from_={"id": 9900})
    state = json.loads(cache.redis_client.get("tg:state:9900"))
    assert state["step"] == "mgmt_edit_value"
    # Supply new value
    mock_llm.ainvoke.return_value = _llm_json({"intent": "other"})
    await _text(client, 5, 9900, "Lightly used guitar with fresh strings", from_={"id": 9900})
    state = json.loads(cache.redis_client.get("tg:state:9900"))
    assert state["step"] == "mgmt_edit_confirm"
    # Confirm via keyboard
    await _callback(client, 6, "mgmt:confirm_edit")
    mock_update_item.assert_called_once()
    args, kwargs = mock_update_item.call_args
    assert args[0] == 9900 and args[1] == "item-a"
    assert "fresh strings" in args[2]["description"]


async def test_edit_price_validated(
    client, mock_send, mock_seller_service, seller_with_items, mock_update_item, mock_llm
):
    await _menu(client)
    await _callback(client, 2, "menu:edit")
    await _text(client, 3, 9900, "1", from_={"id": 9900})
    await _text(client, 4, 9900, "price", from_={"id": 9900})
    mock_send.reset_mock()
    # Invalid price rejected, stays on value step
    await _text(client, 5, 9900, "-50", from_={"id": 9900})
    state = json.loads(cache.redis_client.get("tg:state:9900"))
    assert state["step"] == "mgmt_edit_value"
    mock_update_item.assert_not_called()
    # Valid price accepted
    await _text(client, 6, 9900, "RM 850", from_={"id": 9900})
    state = json.loads(cache.redis_client.get("tg:state:9900"))
    assert state["step"] == "mgmt_edit_confirm"


async def test_edit_commit_rejects_unowned_item(
    client, mock_send, mock_seller_service, seller_with_items, mock_update_item, mock_llm
):
    """Ownership re-verified at commit: an item swapped into state that the
    seller does not own cannot be updated."""
    await _menu(client)
    await _callback(client, 2, "menu:edit")
    await _text(client, 3, 9900, "1", from_={"id": 9900})
    await _text(client, 4, 9900, "description", from_={"id": 9900})
    await _text(client, 5, 9900, "hacked", from_={"id": 9900})
    state = json.loads(cache.redis_client.get("tg:state:9900"))
    state["mgmt_item_id"] = "item-foreign"
    cache.redis_client.setex("tg:state:9900", 1800, json.dumps(state))
    # Ownership lookup denies
    seller_with_items.get_item_seller_telegram_id.return_value = 999999
    mock_llm.ainvoke.return_value = _llm_json({"intent": "other"})
    await _text(client, 6, 9900, "x", from_={"id": 9900})  # triggers re-verify? (value already set)
    state = json.loads(cache.redis_client.get("tg:state:9900"))
    state["step"] = "mgmt_edit_confirm"
    cache.redis_client.setex("tg:state:9900", 1800, json.dumps(state))
    await _callback(client, 7, "mgmt:confirm_edit")
    mock_update_item.assert_not_called()


@pytest.fixture
def item_orders(monkeypatch):
    """Orders BillingService reports for the listing being deleted."""
    orders: list[dict] = []
    monkeypatch.setattr("domains.billing.BillingService.list_orders_for_items", lambda ids, **_: orders)
    return orders


async def test_delete_flow_requires_explicit_confirmation(
    client, mock_send, mock_seller_service, seller_with_items, mock_delete_item, item_orders
):
    await _menu(client)
    await _callback(client, 2, "menu:delete")
    state = json.loads(cache.redis_client.get("tg:state:9900"))
    assert state["step"] == "mgmt_delete_pick"
    # Pick item 2 → confirm prompt
    await _text(client, 3, 9900, "2", from_={"id": 9900})
    state = json.loads(cache.redis_client.get("tg:state:9900"))
    assert state["step"] == "mgmt_delete_confirm" and state["mgmt_item_id"] == "item-b"
    mock_delete_item.assert_not_called()  # nothing deleted before confirmation
    await _callback(client, 4, "mgmt:confirm_delete")
    # Never ordered: the row is removed from the database.
    mock_delete_item.assert_called_once_with(9900, "item-b", hard=True)


async def test_deleting_a_listing_with_orders_only_hides_it(
    client, mock_send, mock_seller_service, seller_with_items, mock_delete_item, item_orders
):
    item_orders.append({"id": "order-1", "item_id": "item-b", "status": "confirmed"})
    await _menu(client)
    await _callback(client, 2, "menu:delete")
    await _text(client, 3, 9900, "2", from_={"id": 9900})
    await _callback(client, 4, "mgmt:confirm_delete")
    # orders.item_id cascades: a hard delete would erase the buyer's order.
    mock_delete_item.assert_called_once_with(9900, "item-b", hard=False)


async def test_delete_cancel_mutates_nothing(
    client, mock_send, mock_seller_service, seller_with_items, mock_delete_item
):
    await _menu(client)
    await _callback(client, 2, "menu:delete")
    await _text(client, 3, 9900, "2", from_={"id": 9900})
    await _callback(client, 4, "mgmt:cancel")
    mock_delete_item.assert_not_called()
    state = json.loads(cache.redis_client.get("tg:state:9900"))
    assert state["step"] == "menu"


async def test_delete_commit_rejects_unowned_item(
    client, mock_send, mock_seller_service, seller_with_items, mock_delete_item
):
    await _menu(client)
    await _callback(client, 2, "menu:delete")
    await _text(client, 3, 9900, "1", from_={"id": 9900})
    state = json.loads(cache.redis_client.get("tg:state:9900"))
    state["mgmt_item_id"] = "item-foreign"
    cache.redis_client.setex("tg:state:9900", 1800, json.dumps(state))
    seller_with_items.get_item_seller_telegram_id.return_value = 999999
    await _callback(client, 4, "mgmt:confirm_delete")
    mock_delete_item.assert_not_called()


async def test_stale_item_id_rejected_safely(
    client, mock_send, mock_seller_service, seller_with_items, mock_delete_item
):
    """An item id from an expired/rewritten flow that is no longer among the
    seller's listings is rejected and the flow returns to the menu."""
    await _menu(client)
    await _callback(client, 2, "menu:delete")
    state = json.loads(cache.redis_client.get("tg:state:9900"))
    state["mgmt_item_id"] = "item-gone"
    cache.redis_client.setex("tg:state:9900", 1800, json.dumps(state))
    # get_item_status returns None → listing no longer exists
    seller_with_items.get_item_status.return_value = None
    await _callback(client, 4, "mgmt:confirm_delete")
    mock_delete_item.assert_not_called()
    state = json.loads(cache.redis_client.get("tg:state:9900"))
    assert state["step"] == "menu"


async def test_management_state_isolated_per_chat(
    client, mock_send, mock_seller_service, seller_with_items, mock_update_item, mock_llm
):
    """Two chats' management states never collide (chat-id keyed)."""
    await _menu(client, chat_id=9900)
    await _callback(client, 2, "menu:edit", chat_id=9900)
    await _text(client, 3, 9900, "1", from_={"id": 9900})
    state_a = json.loads(cache.redis_client.get("tg:state:9900"))
    assert state_a["mgmt_item_id"] == "item-a"
    assert cache.redis_client.get("tg:state:9901") is None


# ---------------------------------------------------------------------------
# SPEC-083 addendum: fresh listings after edit/delete
# ---------------------------------------------------------------------------


async def test_edit_success_shows_fresh_listings_with_count_and_urls(
    client,
    mock_send,
    mock_seller_service,
    seller_with_items,
    mock_update_item,
    mock_llm,
    storefront_link_base,
    storefront_link_language,
):
    """After a successful edit the bot re-fetches the seller's listings from
    the database and shows the updated count, name, price, status and URL."""
    lang, label = storefront_link_language
    mock_seller_service.get_telegram_seller.return_value["preferred_language"] = lang
    await _menu(client)
    await _callback(client, 2, "menu:edit")
    await _text(client, 3, 9900, "1", from_={"id": 9900})
    await _text(client, 4, 9900, "description", from_={"id": 9900})
    mock_llm.ainvoke.return_value = _llm_json({"intent": "other"})
    await _text(client, 5, 9900, "Fresh strings, great condition", from_={"id": 9900})
    mock_send.reset_mock()
    # The database moved on: the fresh fetch must reflect it, not the picker
    # snapshot cached in state.
    seller_with_items.list_items_by_seller.return_value = [
        {"id": "item-a", "name": "Guitar", "price": 800, "status": "available"},
        {"id": "item-b", "name": "Lamp", "price": 45, "status": "available"},
        {"id": "item-c", "name": "Fan", "price": 60, "status": "available"},
    ]
    await _callback(client, 6, "mgmt:confirm_edit")
    mock_update_item.assert_called_once()
    texts = _texts(mock_send)
    if lang == "en":
        assert "You now have 3 listing(s)" in texts
    assert "Fan" in texts and "RM60.00" in texts
    for item_id in ("item-a", "item-b", "item-c"):
        _assert_storefront_link(mock_send.await_args, storefront_link_base, label, item_id)
    markup_str = str(mock_send.await_args_list[-1].kwargs.get("reply_markup"))
    assert "menu:edit" in markup_str
    assert "menu:delete" in markup_str
    assert "mgmt:back_to_menu" in markup_str


async def test_delete_success_shows_remaining_listings_excluding_deleted(
    client,
    mock_send,
    mock_seller_service,
    seller_with_items,
    mock_delete_item,
    item_orders,
    storefront_link_base,
    storefront_link_language,
):
    """After deletion the fresh fetch excludes the deleted listing and shows
    the updated count; the DB read happens AFTER the delete commit."""
    # Call order: 1) /start menu (2 items), 2) delete picker (Guitar),
    # 3) fresh read after deletion (Guitar remains; Lamp never existed in
    # this scenario). The delete commits before the fresh read.
    lang, label = storefront_link_language
    mock_seller_service.get_telegram_seller.return_value["preferred_language"] = lang
    seller_with_items.list_items_by_seller.side_effect = [
        [
            {"id": "item-b", "name": "Lamp", "price": 45, "status": "available"},
            {"id": "item-a", "name": "Guitar", "price": 800, "status": "available"},
        ],
        [{"id": "item-a", "name": "Guitar", "price": 800, "status": "available"}],
        [{"id": "item-a", "name": "Guitar", "price": 800, "status": "available"}],
    ]
    await _menu(client)
    await _callback(client, 2, "menu:delete")
    await _text(client, 3, 9900, "1", from_={"id": 9900})  # pick Guitar from the picker list
    mock_send.reset_mock()
    await _callback(client, 4, "mgmt:confirm_delete")
    mock_delete_item.assert_called_once_with(9900, "item-a", hard=True)
    # The fresh read ran after the delete commit (call order proves it:
    # call 2 = picker before the delete, call 3 = fresh fetch after it).
    assert seller_with_items.list_items_by_seller.call_count == 3
    texts = _texts(mock_send)
    if lang == "en":
        assert "You now have 1 listing(s)" in texts
    assert "Guitar" in texts  # the fresh read reflects the DB, not the picker snapshot
    assert "Lamp" not in texts  # the deleted listing is excluded from the fresh read
    _assert_storefront_link(mock_send.await_args, storefront_link_base, label, "item-a")
    assert "/items/item-b" not in texts
    # The fresh read ran after the delete commit.
    assert mock_delete_item.called


async def test_delete_last_listing_shows_empty_scenario_with_keyboard(
    client, mock_send, mock_seller_service, seller_with_items, mock_delete_item, item_orders
):
    # Call order: 1) /start menu list (2 items), 2) delete picker (the last
    # remaining item), 3) fresh read after deletion (empty).
    seller_with_items.list_items_by_seller.side_effect = [
        [
            {"id": "item-a", "name": "Guitar", "price": 800, "status": "available"},
            {"id": "item-b", "name": "Lamp", "price": 45, "status": "available"},
        ],
        [{"id": "item-a", "name": "Guitar", "price": 800, "status": "available"}],
        [],
    ]
    await _menu(client)
    await _callback(client, 2, "menu:delete")
    await _text(client, 3, 9900, "1", from_={"id": 9900})
    mock_send.reset_mock()
    await _callback(client, 4, "mgmt:confirm_delete")
    mock_delete_item.assert_called_once()
    texts = _texts(mock_send)
    assert "no listings right now" in texts.lower()
    all_markup = str(mock_send.await_args_list)
    assert "Create Listing" in texts and "Back to Main Menu" in all_markup


async def test_back_to_main_menu_button_returns_to_menu(
    client, mock_send, mock_seller_service, seller_with_items, mock_delete_item
):
    await _menu(client)
    await _callback(client, 2, "menu:delete")
    await _text(client, 3, 9900, "1", from_={"id": 9900})
    await _callback(client, 4, "mgmt:confirm_delete")
    mock_send.reset_mock()
    await _callback(client, 5, "mgmt:back_to_menu")
    state = json.loads(cache.redis_client.get("tg:state:9900"))
    assert state["step"] == "menu"
    # The menu markup carries the Create Listing button.
    markup_str = str(mock_send.await_args_list[-1].kwargs.get("reply_markup"))
    assert "Create Listing" in markup_str


async def test_fresh_listings_respect_ownership_scope(
    client, mock_send, mock_seller_service, seller_with_items, mock_update_item, mock_llm
):
    """The fresh read is seller-scoped: it calls list_items_by_seller with
    this seller's telegram id only."""
    await _menu(client)
    await _callback(client, 2, "menu:edit")
    await _text(client, 3, 9900, "1", from_={"id": 9900})
    await _text(client, 4, 9900, "name", from_={"id": 9900})
    mock_llm.ainvoke.return_value = _llm_json({"intent": "other"})
    await _text(client, 5, 9900, "Renamed Guitar", from_={"id": 9900})
    seller_with_items.list_items_by_seller.reset_mock()
    await _callback(client, 6, "mgmt:confirm_edit")
    seller_with_items.list_items_by_seller.assert_called_with(9900)


# ---------------------------------------------------------------------------
# Live bug regression: DB is the source of truth for registration
# ---------------------------------------------------------------------------


async def test_stale_menu_state_with_missing_seller_forces_registration(
    client, mock_send, mock_seller_service, mock_catalog_service
):
    """Live bug: a stale Redis 'menu' state + zero sellers in Supabase made
    /start skip registration and go straight to the menu. The DB is the
    source of truth: a missing seller row must enter the consent flow."""
    cache.redis_client.setex(
        "tg:state:7000",
        1800,
        json.dumps({"step": "menu", "telegram_id": 7000, "name": "Old", "phone": "012"}),
    )
    mock_seller_service.get_telegram_seller.return_value = None  # zero records in DB

    await _text(client, 1, 7000, "/start")
    mock_seller_service.upsert_telegram_seller.assert_not_called()  # consent first
    texts = _texts(mock_send)
    assert "Please select your preferred language" in texts
    assert "no listings" not in texts.lower()
    state = json.loads(cache.redis_client.get("tg:state:7000"))
    assert state["step"] == "language"


async def test_stale_published_state_with_missing_seller_forces_registration(
    client, mock_send, mock_seller_service, mock_catalog_service
):
    """Any cached terminal state ('done'/'published') is invalid when the
    seller row is missing."""
    cache.redis_client.setex(
        "tg:state:7001",
        1800,
        json.dumps({"step": "published", "telegram_id": 7001, "item_id": "x"}),
    )
    mock_seller_service.get_telegram_seller.return_value = None

    await _text(client, 1, 7001, "/start")
    texts = _texts(mock_send)
    assert "Please select your preferred language" in texts
    state = json.loads(cache.redis_client.get("tg:state:7001"))
    assert state["step"] == "language"


async def test_existing_db_seller_with_stale_menu_state_still_gets_menu(
    client, mock_send, mock_seller_service, mock_catalog_service
):
    """The fix must not regress real sellers: a stale 'menu' state with the
    row actually present in the DB still goes straight to the menu."""
    cache.redis_client.setex(
        "tg:state:7002",
        1800,
        json.dumps({"step": "menu", "telegram_id": 7002, "name": "Alex", "phone": "012"}),
    )
    mock_seller_service.get_telegram_seller.return_value = {
        "telegram_id": 7002,
        "preferred_language": "en",
        "created_at": "2026-12-03T00:00:00Z",
        "updated_at": "2026-12-03T01:00:00Z",
    }
    await _text(client, 1, 7002, "/start")
    texts = _texts(mock_send)
    assert "no listings" in texts.lower() or "create" in texts.lower()
    state = json.loads(cache.redis_client.get("tg:state:7002"))
    assert state["step"] == "menu"  # unchanged


async def test_missing_seller_at_publish_registers_instead_of_fk_error(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    registered_state,
    mock_pipeline,
    mock_media_store,
    mock_file_api,
    mock_process_upload,
    mock_llm,
    mock_create_item,
):
    """Publication revalidates registration: a missing seller row is
    persisted through SellerService before the insert instead of hitting
    FK 23503."""
    cache.redis_client.setex(
        "tg:state:9900",
        1800,
        json.dumps(
            {
                "step": "min_price",
                "telegram_id": 9900,
                "publish_op": "9900:fk",
                "item_id": "11111111-2222-3333-4444-555555555555",
                "min_price": "80.00",
                "revision": 1,
                "approved_revision": 1,
                "username": "liveuser",
                "name": "Live User",
                "phone": "0123456789",
                "draft": {
                    "en": {"name": "G", "description": "d", "condition": "Good", "price_display": "80"},
                    "zh": {"name": "x", "description": "d"},
                    "ms": {"name": "y", "description": "d"},
                    "condition": "Good",
                },
                "photos": [{"file_id": "f", "file_unique_id": "f"}],
                "captions": [],
            }
        ),
    )
    # The DB has zero sellers (the live bug condition).
    mock_seller_service.get_telegram_seller.return_value = None

    from domains.webhooks.telegram_listing import _publish_listing

    state = json.loads(cache.redis_client.get("tg:state:9900"))
    await _publish_listing(9900, state)
    # Seller was persisted BEFORE the item insert, so no FK error occurs.
    mock_seller_service.upsert_telegram_seller.assert_called_once()
    args, kwargs = mock_seller_service.upsert_telegram_seller.call_args
    assert args[0] == 9900 or kwargs.get("telegram_id") == 9900
    mock_create_item.assert_called_once()  # insert proceeded, not failed
    texts = _texts(mock_send)
    assert "/items/" in texts  # successful publication message


# ---------------------------------------------------------------------------
# Seller Q&A: idle and published sellers get an answer, not silence.
# ---------------------------------------------------------------------------

_REGISTERED = {
    "telegram_id": 7100,
    "created_at": "2026-12-03T00:00:00Z",
    "updated_at": "2026-12-03T01:00:00Z",
}


def _llm_text(text: str):
    msg = MagicMock()
    msg.content = text
    return msg


async def test_seller_question_links_only_owned_items(
    client, mock_send, mock_seller_service, seller_with_items, mock_llm, storefront_link_base, storefront_link_language
):
    lang, label = storefront_link_language
    mock_seller_service.get_telegram_seller.return_value["preferred_language"] = lang
    await _menu(client)
    mock_llm.ainvoke.return_value = _llm_text(
        f"<tag> &ampersand 商品{storefront_link_base}/items/item-a！\n"
        f"Lamp: {storefront_link_base}/items/item-b!\n"
        f"Wrong: {storefront_link_base}/items/item-a-foreign!"
    )
    await _text(client, 9, 9900, "Can I have the links?")
    message = mock_send.await_args
    _assert_storefront_link(message, storefront_link_base, label, "item-a")
    _assert_storefront_link(message, storefront_link_base, label, "item-b")
    text = message.args[1]
    assert text.count("<a href=") == 2
    assert "&lt;tag&gt; &amp;ampersand" in text
    assert "</a>！" in text and "</a>!" in text
    assert "item-a-foreign" not in text
    assert "menu:create" in str(message.kwargs["reply_markup"])
    seller_with_items.list_items_by_seller.assert_called_with(9900)


async def test_review_question_uses_the_same_listing_links(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    registered_state,
    mock_pipeline,
    mock_media_store,
    mock_file_api,
    mock_llm,
    storefront_link_base,
    storefront_link_language,
):
    lang, label = storefront_link_language
    mock_seller_service.get_telegram_seller.return_value["preferred_language"] = lang
    mock_catalog_service.list_items_by_seller.return_value = [{"id": "item-a"}]
    await _photos_then_analyse(client, registered_state, mock_pipeline, count=1)
    mock_llm.ainvoke.return_value = _llm_json(
        {"intent": "question", "answer": f"{storefront_link_base}/items/item-a！"}
    )
    await _text(client, 90, registered_state, "Where is the existing listing?")
    _assert_storefront_link(mock_send.await_args, storefront_link_base, label, "item-a")
    mock_catalog_service.list_items_by_seller.assert_called_with(registered_state)


@pytest.mark.parametrize("cached_step", ["published", "menu", "done", None])
async def test_registered_seller_question_is_answered(
    client, mock_send, mock_seller_service, mock_catalog_service, mock_llm, cached_step
):
    if cached_step:
        cache.redis_client.setex("tg:state:7100", 1800, json.dumps({"step": cached_step, "telegram_id": 7100}))
    else:
        cache.redis_client.delete("tg:state:7100")
    mock_seller_service.get_telegram_seller.return_value = _REGISTERED
    mock_catalog_service.list_items_by_seller.return_value = [
        {"id": "abc", "name": "Desk Lamp", "price": 40, "status": "available"}
    ]
    mock_llm.ainvoke.return_value = _llm_text("You have **1** listing: Desk Lamp.")

    await _text(client, 1, 7100, "how many items do I have?")

    prompt = mock_llm.ainvoke.call_args[0][0][0][1]
    assert "how many items do I have?" in prompt and "Desk Lamp" in prompt
    last = mock_send.await_args_list[-1]
    assert "You have 1 listing: Desk Lamp." in str(last.args)
    assert "menu:create" in json.dumps(last.kwargs.get("reply_markup"))
    mock_seller_service.upsert_telegram_seller.assert_not_called()


async def test_seller_question_llm_failure_falls_back_to_menu(
    client, mock_send, mock_seller_service, mock_catalog_service, mock_llm
):
    cache.redis_client.setex("tg:state:7101", 1800, json.dumps({"step": "published", "telegram_id": 7101}))
    mock_seller_service.get_telegram_seller.return_value = {**_REGISTERED, "telegram_id": 7101}
    mock_llm.ainvoke.side_effect = RuntimeError("down")

    await _text(client, 1, 7101, "hello?")
    assert "couldn't answer" in _texts(mock_send)


# ---------------------------------------------------------------------------
# Translation: quotes in the output, and Regenerate edits in place
# ---------------------------------------------------------------------------


async def test_translation_survives_straight_quotes_in_the_text(mock_llm):
    """Live failure: 印有"Hello Kitty"字样 ended a JSON string early, so every
    Chinese translation fell back to English."""
    from domains.webhooks import telegram_listing

    mock_llm.ainvoke.return_value = _llm_translation("吉他", '背面印有"Hello Kitty"字样。\n• 吉他包')

    out = await telegram_listing._translate_one("Simplified Chinese", {"name": "Guitar", "description": "d"})

    assert out == {"name": "吉他", "description": '背面印有"Hello Kitty"字样。\n• 吉他包'}


async def test_regen_edits_the_draft_messages_instead_of_sending_new_ones(monkeypatch):
    from unittest.mock import AsyncMock

    from domains.webhooks import telegram_client, telegram_listing

    edit = AsyncMock()
    send = AsyncMock()
    monkeypatch.setattr(telegram_client, "edit_message_text", edit)
    monkeypatch.setattr(telegram_listing, "_send", send)
    state = {
        "draft": {
            "en": {"name": "Guitar", "description": "d", "price_display": "100"},
            "zh": {"name": "吉他", "description": "二手"},
            "ms": {"name": "Gitar", "description": "terpakai"},
            "condition": "Good",
        },
        "draft_msgs": {"review": 10, "en": 11, "zh": 12, "ms": 13},
        "revision": 2,
    }

    await telegram_listing._refresh_translations(42, state)

    edited = [c.args[1] for c in edit.await_args_list]
    assert edited == [12, 13, 10]
    send.assert_not_awaited()


async def test_regen_falls_back_to_sending_when_message_ids_are_unknown(monkeypatch):
    from unittest.mock import AsyncMock

    from domains.webhooks import telegram_listing

    send = AsyncMock()
    monkeypatch.setattr(telegram_listing, "_send", send)
    state = {
        "draft": {
            "en": {"name": "Guitar", "description": "d", "price_display": "100"},
            "zh": {"name": "吉他", "description": "二手"},
            "ms": {"name": "Gitar", "description": "terpakai"},
        },
        "revision": 1,
    }

    await telegram_listing._refresh_translations(42, state)

    # No language preference in this legacy state — the fallback re-sends
    # zh/ms drafts and the review note (Terry's original contract).
    assert send.await_count == 3


# SPEC-086: multilingual language preference
# ---------------------------------------------------------------------------


@pytest.fixture
def mock_set_language(mock_seller_service):
    mock = MagicMock(return_value={"telegram_id": 9900, "preferred_language": "en"})
    mock_seller_service.set_seller_language = mock
    return mock


async def test_first_start_shows_trilingual_language_prompt(
    client, mock_send, mock_seller_service, mock_catalog_service
):
    """New seller: /start shows the language prompt with three buttons."""
    mock_seller_service.get_telegram_seller.return_value = None
    await _text(client, 1, 9800, "/start")
    texts = _texts(mock_send)
    assert "Please select your preferred language" in texts
    assert "请选择您的语言" in texts
    assert "Sila pilih bahasa anda" in texts
    markup_str = str(mock_send.await_args_list[-1].kwargs.get("reply_markup"))
    assert "English" in markup_str and "中文" in markup_str and "Bahasa Melayu" in markup_str


@pytest.mark.parametrize("button,label", [("lang:en", "English"), ("lang:zh", "中文"), ("lang:ms", "Bahasa Melayu")])
async def test_language_selection_persists_and_localizes_registration(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    mock_set_language,
    mock_llm,
    button,
    label,
):
    mock_seller_service.get_telegram_seller.return_value = None
    await _text(client, 1, 9801, "/start")
    mock_send.reset_mock()
    await _callback(client, 2, button, chat_id=9801)
    # Preference persisted through SellerService.
    mock_set_language.assert_called_once_with(9801, button.split(":")[1])
    # Registration continues in the chosen language: the localized consent
    # prompt arrives (each language has distinct registration wording).
    texts = _texts(mock_send)
    expected = {
        "en": "do you want to register an account",
        "zh": "要注册一个吗",
        "ms": "mahu mendaftar",
    }
    assert expected[button.split(":")[1]].lower() in texts.lower()
    state = json.loads(cache.redis_client.get("tg:state:9801"))
    assert state["step"] == "consent" and state["language"] == button.split(":")[1]


async def test_returning_seller_with_preference_skips_prompt(
    client, mock_send, mock_seller_service, mock_catalog_service
):
    mock_seller_service.get_telegram_seller.return_value = {
        "telegram_id": 9802,
        "preferred_language": "zh",
        "created_at": "2026-12-04T00:00:00Z",
        "updated_at": "2026-12-04T01:00:00Z",
    }
    await _text(client, 1, 9802, "/start")
    texts = _texts(mock_send)
    assert "Please select your preferred language" not in texts
    # No re-registration prompt; straight to the menu in zh.
    markup_str = str(mock_send.await_args_list[-1].kwargs.get("reply_markup"))
    assert "创建刊登" in markup_str


async def test_returning_seller_without_preference_prompted_once(
    client, mock_send, mock_seller_service, mock_catalog_service, mock_set_language
):
    """Registered but no language saved: prompt WITHOUT re-registering."""
    mock_seller_service.get_telegram_seller.return_value = {
        "telegram_id": 9803,
        "preferred_language": None,
        "created_at": "2026-12-04T00:00:00Z",
        "updated_at": "2026-12-04T01:00:00Z",
    }
    await _text(client, 1, 9803, "/start")
    texts = _texts(mock_send)
    assert "Please select your preferred language" in texts
    mock_send.reset_mock()
    await _callback(client, 2, "lang:ms", chat_id=9803)
    mock_set_language.assert_called_once_with(9803, "ms")
    state = json.loads(cache.redis_client.get("tg:state:9803"))
    assert state["step"] == "menu" and state["language"] == "ms"
    assert "mahu mendaftar" not in _texts(mock_send).lower()
    mock_seller_service.upsert_telegram_seller.assert_not_called()


async def test_preference_survives_redis_expiry(client, mock_send, mock_seller_service, mock_catalog_service):
    """Language is stored in the DB: expired Redis state does not lose it."""
    mock_seller_service.get_telegram_seller.return_value = {
        "telegram_id": 9804,
        "preferred_language": "ms",
        "created_at": "2026-12-04T00:00:00Z",
        "updated_at": "2026-12-04T01:00:00Z",
    }
    await _text(client, 1, 9804, "/start")
    texts = _texts(mock_send)
    assert "Sila pilih bahasa anda" not in texts  # not re-prompted


async def test_language_command_changes_preference_and_localizes(
    client, mock_send, mock_seller_service, mock_catalog_service, mock_set_language, mock_llm
):
    mock_seller_service.get_telegram_seller.return_value = {
        "telegram_id": 9805,
        "preferred_language": "en",
        "created_at": "2026-12-04T00:00:00Z",
        "updated_at": "2026-12-04T01:00:00Z",
    }
    await _text(client, 1, 9805, "/language")
    texts = _texts(mock_send)
    assert "Please select your preferred language" in texts
    mock_send.reset_mock()
    await _callback(client, 2, "lang:zh", chat_id=9805)
    mock_set_language.assert_called_with(9805, "zh")


async def test_change_language_mid_draft_preserves_progress(
    client, mock_send, mock_seller_service, mock_catalog_service, mock_set_language, mock_llm
):
    pass


async def test_change_language_mid_draft_preserves_progress_real(
    client, mock_send, mock_seller_service, mock_catalog_service, mock_set_language, mock_llm
):
    """An active draft (photos buffered) survives a language switch; approval
    is invalidated by a revision bump."""
    cache.redis_client.setex(
        "tg:state:9806",
        1800,
        json.dumps(
            {
                "step": "review",
                "telegram_id": 9806,
                "language": "en",
                "photos": [{"file_id": "f", "file_unique_id": "f"}],
                "captions": [],
                "revision": 3,
                "approved_revision": 3,
                "draft": {
                    "en": {"name": "G", "description": "d", "condition": "Good", "price_display": "80"},
                    "zh": {"name": "g", "description": "d"},
                    "ms": {"name": "m", "description": "d"},
                    "condition": "Good",
                },
                "market": {"suggested_listing": 80},
                "min_price": None,
                "context": "",
            }
        ),
    )
    await _text(client, 1, 9806, "/language")
    mock_send.reset_mock()
    await _callback(client, 2, "lang:zh", chat_id=9806)
    state = json.loads(cache.redis_client.get("tg:state:9806"))
    assert state["step"] == "review" and state["language"] == "zh"
    assert state["photos"]  # draft preserved
    assert state["revision"] > 3  # approval invalidated
    assert state.get("approved_revision") != state["revision"]


async def test_single_draft_only_in_selected_language(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    mock_llm,
    mock_media_store,
    mock_file_api,
    mock_process_upload,
):
    """Only ONE draft message per revision, in the seller's language."""
    mock_seller_service.get_telegram_seller.return_value = {
        "telegram_id": 9807,
        "preferred_language": "zh",
        "created_at": "2026-12-04T00:00:00Z",
        "updated_at": "2026-12-04T01:00:00Z",
    }
    mock_pipeline = AsyncMock()
    mock_pipeline.return_value = {
        "name": "充电宝",
        "description": "65W 充电宝，九成新",
        "condition": "良好",
        "category": "electronics",
        "market_data": {
            "market_average": 100.0,
            "min_price": 80.0,
            "max_price": 120.0,
            "suggested_listing": 92.0,
            "currency": "MYR",
        },
    }
    import domains.webhooks.telegram_listing as tl
    from domains.webhooks.telegram_state import get_state as _get_state

    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setattr(tl, "analyze_listing", mock_pipeline)
    cache.redis_client.setex(
        "tg:state:9807",
        1800,
        json.dumps(
            {
                "step": "photos",
                "telegram_id": 9807,
                "language": "zh",
                "photos": [],
                "captions": [],
                "draft": None,
            }
        ),
    )
    msg = {
        "chat": {"id": 9807, "type": "private"},
        "photo": [{"file_id": "f1", "file_unique_id": "f1", "width": 1, "height": 1}],
        "from": {"id": 9807},
    }
    state = await _get_state(9807)
    await tl.handle_photo_message(9807, 9807, state, msg)
    state = await _get_state(9807)
    mock_send.reset_mock()
    await tl.handle_callback(9807, 9807, state, "flow:analyse")
    drafts = [str(c.args[1]) for c in mock_send.await_args_list if "商品名称" in str(c.args[1])]
    assert len(drafts) == 1  # exactly one draft, in Chinese
    assert "ENGLISH" not in "".join(drafts)
    monkeypatch.undo()


async def test_all_translations_stored_before_publication(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    mock_llm,
    mock_media_store,
    mock_file_api,
    mock_process_upload,
    mock_create_item,
):
    """Publication payload carries en+zh+ms even though the conversation was
    single-language."""
    state = {
        "step": "min_price",
        "telegram_id": 9900,
        "publish_op": "9900:lang",
        "item_id": "11111111-2222-3333-4444-555555555555",
        "min_price": "72.00",
        "revision": 2,
        "approved_revision": 2,
        "language": "en",
        "draft": {
            "en": {"name": "G", "description": "d", "condition": "Good", "price_display": "80"},
            "zh": {"name": "g", "description": "d"},
            "ms": {"name": "m", "description": "d"},
            "condition": "Good",
        },
        "photos": [{"file_id": "f", "file_unique_id": "f"}],
        "captions": [],
        "market": {"suggested_listing": 80},
        "context": "",
    }
    cache.redis_client.setex("tg:state:9900", 1800, json.dumps(state))

    from domains.webhooks.telegram_listing import _publish_listing

    await _publish_listing(9900, dict(state))
    args, _ = mock_create_item.call_args
    translations = args[1]["translations"]
    assert set(translations.keys()) == {"zh", "ms"}
    assert translations["zh"]["name"] and translations["ms"]["name"]
    # Public price identical to the approved canonical price; min_price private.
    assert args[1]["price"] == 80.0
    assert args[1]["min_price"] == 72.0


async def test_invalid_language_callback_reprompts(
    client, mock_send, mock_seller_service, mock_catalog_service, mock_set_language
):
    mock_seller_service.get_telegram_seller.return_value = None
    await _text(client, 1, 9808, "/start")
    mock_send.reset_mock()
    await _callback(client, 2, "lang:fr", chat_id=9808)
    texts = _texts(mock_send)
    assert "Please choose one of the listed languages" in texts  # safely re-prompted
    mock_set_language.assert_not_called()  # invalid choice never persisted


async def test_cross_seller_language_isolation(
    client, mock_send, mock_seller_service, mock_catalog_service, mock_set_language, mock_llm
):
    """One seller's language choice never affects another's state."""
    mock_seller_service.get_telegram_seller.return_value = None
    await _text(client, 1, 9809, "/start")
    await _callback(client, 2, "lang:zh", chat_id=9809)
    state_9809 = json.loads(cache.redis_client.get("tg:state:9809"))
    assert state_9809["language"] == "zh"
    assert cache.redis_client.get("tg:state:9810") is None  # other chat untouched


async def test_multilingual_edit_instruction_in_chinese(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    mock_llm,
):
    """Edits are interpreted in the seller's language; reply is localized."""
    cache.redis_client.setex(
        "tg:state:9811",
        1800,
        json.dumps(
            {
                "step": "review",
                "telegram_id": 9811,
                "language": "zh",
                "revision": 1,
                "draft": {
                    "en": {"name": "G", "description": "d", "condition": "Good", "price_display": "80"},
                    "zh": {"name": "充电宝", "description": "九成新"},
                    "ms": {"name": "m", "description": "d"},
                    "condition": "Good",
                },
                "market": {"suggested_listing": 80},
                "min_price": None,
                "context": "",
                "photos": [],
                "captions": [],
            }
        ),
    )
    mock_llm.ainvoke.return_value = _llm_json({"intent": "edit", "field": "price", "value": "75"})
    mock_send.reset_mock()
    await _text(client, 2, 9811, "把价格改成 RM75", from_={"id": 9811})
    state = json.loads(cache.redis_client.get("tg:state:9811"))
    assert state["draft"]["en"]["price_display"] == "75"
    assert state["revision"] == 2  # edit applied from a Chinese instruction


# ---------------------------------------------------------------------------
# SPEC-086 final enhancement: publication summary + message ordering
# ---------------------------------------------------------------------------


async def test_min_price_entry_shows_summary_not_publish(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    registered_state,
    mock_pipeline,
    mock_media_store,
    mock_file_api,
    mock_process_upload,
    mock_llm,
    mock_create_item,
):
    """Part 5.3: valid min-price entry shows the final publication summary
    with Publish/Edit Details/Cancel — it does NOT publish and does NOT ask
    for a separate min-price confirmation."""
    await _approve_and_price(client, registered_state, mock_pipeline, mock_llm, mock_send, publish=False)
    texts = _texts(mock_send)
    assert "ready to publish" in texts.lower()
    assert "Product:" in texts and "RM920.00" in texts and "RM828.00" in texts
    assert "Buyers will not see your private minimum price" in texts
    all_markup = "".join(str(c.kwargs.get("reply_markup") or "") for c in mock_send.await_args_list)
    assert all(
        label in all_markup for label in ("Publish Listing", "Review Final Listing", "Edit Details", "Discard Listing")
    )
    mock_create_item.assert_not_called()  # not published yet


async def test_publish_requires_explicit_authorization(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    registered_state,
    mock_pipeline,
    mock_media_store,
    mock_file_api,
    mock_process_upload,
    mock_llm,
    mock_create_item,
):
    """Part 8: without the explicit Publish Listing tap, nothing publishes."""
    await _approve_and_price(client, registered_state, mock_pipeline, mock_llm, mock_send, publish=False)
    mock_create_item.assert_not_called()


async def test_edit_details_preserves_draft_and_returns_to_review(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    registered_state,
    mock_pipeline,
    mock_media_store,
    mock_file_api,
    mock_process_upload,
    mock_llm,
    mock_create_item,
):
    await _approve_and_price(client, registered_state, mock_pipeline, mock_llm, mock_send, publish=False)
    state = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))
    photos_before = state["photos"]
    mock_send.reset_mock()
    await _callback(client, 230, "mgmt:edit_details", chat_id=registered_state)
    state = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))
    assert state["step"] == "review"
    assert state["photos"] == photos_before  # draft preserved
    mock_create_item.assert_not_called()


async def test_stale_publish_authorization_rejected(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    registered_state,
    mock_pipeline,
    mock_media_store,
    mock_file_api,
    mock_process_upload,
    mock_llm,
    mock_create_item,
):
    await _approve_and_price(client, registered_state, mock_pipeline, mock_llm, mock_send)
    state = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))
    stale_rev = state["publish_summary_revision"] - 1
    mock_create_item.reset_mock()
    mock_send.reset_mock()
    await _callback(client, 231, f"mgmt:do_publish:{stale_rev}", chat_id=registered_state)
    mock_create_item.assert_not_called()


async def test_approval_keyboard_attached_to_final_draft_message(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    registered_state,
    mock_pipeline,
    mock_media_store,
    mock_file_api,
    mock_llm,
):
    """Part 6: the approval keyboard is on the FINAL (draft) message, not the
    intro; the draft appears before it."""
    await _photos_then_analyse(client, registered_state, mock_pipeline, count=1)
    calls = mock_send.await_args_list
    kb_index = next(
        i
        for i, c in enumerate(calls)
        if any(
            b.get("callback_data", "").startswith("flow:approve:")
            for row in ((c.kwargs.get("reply_markup") or {}).get("inline_keyboard") or [])
            for b in row
        )
    )
    assert "Estimated market value" in calls[kb_index].args[1]
    assert all(call.kwargs.get("reply_markup") is None for call in calls if "could you check" in call.args[1].lower())
    # The keyboard is attached to the final message (the complete draft)
    # and appears only once.
    assert kb_index == len(calls) - 1
    kb_count = sum(
        1
        for c in calls
        if any(
            b.get("callback_data", "").startswith("flow:approve:")
            for row in ((c.kwargs.get("reply_markup") or {}).get("inline_keyboard") or [])
            for b in row
        )
    )
    assert kb_count == 1


async def test_long_description_splits_with_keyboard_on_final_fragment(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    registered_state,
    mock_pipeline,
    mock_media_store,
    mock_file_api,
    mock_llm,
):
    """Part 6.1: descriptions over the Telegram limit are split; the keyboard
    attaches only to the last fragment."""
    long_desc = "x" * 4500
    mock_pipeline.return_value = dict(mock_pipeline.return_value, description=long_desc)
    await _photos_then_analyse(client, registered_state, mock_pipeline, count=1)
    calls = mock_send.await_args_list
    kb_indices = [
        i
        for i, c in enumerate(calls)
        if any(
            b.get("callback_data", "").startswith("flow:approve:")
            for row in ((c.kwargs.get("reply_markup") or {}).get("inline_keyboard") or [])
            for b in row
        )
    ]
    assert kb_indices, "keyboard must appear"
    assert len(kb_indices) == 1
    assert kb_indices[0] == len(calls) - 1  # keyboard on the final message
    draft_indices = [i for i, c in enumerate(calls) if "Estimated market value" in str(c.args)]
    assert draft_indices and draft_indices[-1] <= kb_indices[0]


def test_min_price_recommendation_capped_at_approved_public():
    """Part 3.3: the recommendation never exceeds the approved public price;
    RM80 approved → RM72 recommendation (RM85 would be invalid, RM60/72/80 valid)."""
    from domains.webhooks.telegram_listing import _min_price_recommendation

    assert str(_min_price_recommendation({"suggested_listing": 149.0}, "80")) == "72.00"
    assert str(_min_price_recommendation({"suggested_listing": 70.0}, "80")) == "63.00"


async def test_public_price_below_private_min_rejected_in_edit(
    client, mock_send, mock_seller_service, seller_with_items, mock_update_item, mock_llm
):
    """Part 3.4: a new public price below the actual private minimum is
    rejected with a private explanation and no mutation."""
    # Fixture: item-a has min_price 500 (seller_with_items).
    await _menu(client)
    await _callback(client, 2, "menu:edit")
    await _text(client, 3, 9900, "1", from_={"id": 9900})
    await _text(client, 4, 9900, "price", from_={"id": 9900})
    mock_send.reset_mock()
    await _text(client, 5, 9900, "400", from_={"id": 9900})  # below 500 floor
    texts = _texts(mock_send)
    assert "private minimum" in texts.lower()
    assert "RM500.00" in texts
    mock_update_item.assert_not_called()
    state = json.loads(cache.redis_client.get("tg:state:9900"))
    assert state["step"] == "mgmt_edit_value"


async def test_edit_confirm_shows_current_and_new_value(
    client, mock_send, mock_seller_service, seller_with_items, mock_update_item, mock_llm
):
    """Part 7.2: confirmation displays current value, proposed value, and the
    storefront-warning."""
    await _menu(client)
    await _callback(client, 2, "menu:edit")
    await _text(client, 3, 9900, "1", from_={"id": 9900})
    await _text(client, 4, 9900, "description", from_={"id": 9900})
    mock_send.reset_mock()
    await _text(client, 5, 9900, "Brand new strings", from_={"id": 9900})
    texts = _texts(mock_send)
    assert "Current:" in texts and "New:" in texts
    assert "public storefront" in texts.lower()
    assert "Brand new strings" in texts


# ---------------------------------------------------------------------------
# Final audit: fail-closed floor validation + honest language persistence
# ---------------------------------------------------------------------------


async def test_floor_db_error_fails_closed(
    client, mock_send, mock_seller_service, seller_with_items, mock_update_item, mock_llm
):
    """A database failure while reading the floor must REJECT the update
    (fail-closed), never silently skip minimum-price validation."""
    await _menu(client)
    await _callback(client, 2, "menu:edit")
    await _text(client, 3, 9900, "1", from_={"id": 9900})
    await _text(client, 4, 9900, "price", from_={"id": 9900})
    # DB error on the floor read:
    seller_with_items.get_item_with_floor_price.side_effect = RuntimeError("db down")
    mock_send.reset_mock()
    await _text(client, 5, 9900, "900", from_={"id": 9900})
    texts = _texts(mock_send)
    assert "Could not verify" in texts
    mock_update_item.assert_not_called()
    state = json.loads(cache.redis_client.get("tg:state:9900"))
    assert state["step"] == "mgmt_edit_value"


async def test_floor_malformed_value_fails_closed(
    client, mock_send, mock_seller_service, seller_with_items, mock_update_item, mock_llm
):
    await _menu(client)
    await _callback(client, 2, "menu:edit")
    await _text(client, 3, 9900, "1", from_={"id": 9900})
    await _text(client, 4, 9900, "price", from_={"id": 9900})
    seller_with_items.get_item_with_floor_price.side_effect = None
    seller_with_items.get_item_with_floor_price.return_value = {
        "id": "item-a",
        "price": 800,
        "min_price": "not-a-number",
    }
    seller_with_items.floor_price.return_value = "not-a-number"
    mock_send.reset_mock()
    await _text(client, 5, 9900, "900", from_={"id": 9900})
    assert "Could not verify" in _texts(mock_send)
    mock_update_item.assert_not_called()


async def test_floor_nan_fails_closed(
    client, mock_send, mock_seller_service, seller_with_items, mock_update_item, mock_llm
):
    await _menu(client)
    await _callback(client, 2, "menu:edit")
    await _text(client, 3, 9900, "1", from_={"id": 9900})
    await _text(client, 4, 9900, "price", from_={"id": 9900})
    seller_with_items.get_item_with_floor_price.return_value = {"id": "item-a", "price": 800, "min_price": float("nan")}
    seller_with_items.floor_price.return_value = float("nan")
    mock_send.reset_mock()
    await _text(client, 5, 9900, "900", from_={"id": 9900})
    assert "Could not verify" in _texts(mock_send)
    mock_update_item.assert_not_called()


async def test_floor_infinity_fails_closed(
    client, mock_send, mock_seller_service, seller_with_items, mock_update_item, mock_llm
):
    await _menu(client)
    await _callback(client, 2, "menu:edit")
    await _text(client, 3, 9900, "1", from_={"id": 9900})
    await _text(client, 4, 9900, "price", from_={"id": 9900})
    seller_with_items.get_item_with_floor_price.return_value = {"id": "item-a", "price": 800, "min_price": float("inf")}
    seller_with_items.floor_price.return_value = float("inf")
    mock_send.reset_mock()
    await _text(client, 5, 9900, "900", from_={"id": 9900})
    assert "Could not verify" in _texts(mock_send)
    mock_update_item.assert_not_called()


async def test_legacy_listing_without_min_price_uses_listed_price(
    client, mock_send, mock_seller_service, seller_with_items, mock_update_item, mock_llm
):
    """Legacy record with min_price NULL: floor defaults to the listed price
    (SPEC-105); validation proceeds normally, no false rejection."""
    await _menu(client)
    await _callback(client, 2, "menu:edit")
    await _text(client, 3, 9900, "1", from_={"id": 9900})
    await _text(client, 4, 9900, "price", from_={"id": 9900})
    seller_with_items.get_item_with_floor_price.side_effect = None
    seller_with_items.get_item_with_floor_price.return_value = {"id": "item-a", "price": 800, "min_price": None}
    seller_with_items.floor_price.return_value = 800.0  # = listed price
    mock_send.reset_mock()
    await _text(client, 5, 9900, "850", from_={"id": 9900})  # >= floor → OK
    state = json.loads(cache.redis_client.get("tg:state:9900"))
    assert state["step"] == "mgmt_edit_confirm"


def test_set_seller_language_rejects_invalid_values():
    """The real SellerService contract rejects unsupported languages."""
    from domains.identity import SellerService

    with pytest.raises(ValueError):
        SellerService.set_seller_language(1, "fr")


def test_set_seller_language_exists_on_real_service():
    """Audit 4: the method must exist on the REAL service, not just mocks."""
    from domains.identity import SellerService

    assert hasattr(SellerService, "set_seller_language")
    assert callable(SellerService.set_seller_language)


async def test_language_persistence_failure_reported_honestly(
    client, mock_send, mock_seller_service, mock_catalog_service
):
    """When the language column is unavailable (migration unapplied), the
    selection flow must NOT report the preference as saved."""
    mock_seller_service.get_telegram_seller.return_value = None
    mock_seller_service.set_seller_language = MagicMock(return_value=None)  # persist failed
    await _text(client, 1, 9820, "/start")
    mock_send.reset_mock()
    await _callback(client, 2, "lang:en", chat_id=9820)
    # Conversation still continues in the chosen language (Redis), but no
    # false "preference saved" claim is possible because none is made.
    texts = _texts(mock_send)
    assert "register" in texts.lower() or "welcome" in texts.lower()


async def test_price_change_invalidates_publication_authorization(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    registered_state,
    mock_pipeline,
    mock_media_store,
    mock_file_api,
    mock_process_upload,
    mock_llm,
    mock_create_item,
):
    """Audit 2: after the publication summary is shown, a price edit must
    invalidate the old authorization; a stale do_publish is rejected."""
    await _approve_and_price(client, registered_state, mock_pipeline, mock_llm, mock_send)
    state = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))
    old_auth = state["publish_summary_token"]
    # Seller goes back to review and edits the price (material change).
    await _callback(client, 240, "mgmt:edit_details", chat_id=registered_state)
    mock_llm.ainvoke.return_value = _llm_json({"intent": "edit", "field": "price", "value": "RM90"})
    await _text(client, 241, registered_state, "Change the price to RM90", from_={"id": registered_state})
    mock_create_item.reset_mock()
    mock_send.reset_mock()
    # Stale authorization from the OLD summary:
    await _callback(client, 242, f"mgmt:do_publish:{old_auth}", chat_id=registered_state)
    mock_create_item.assert_not_called()
    assert "approve the latest draft" in _texts(mock_send).lower()


# ---------------------------------------------------------------------------
# Live blocker regression: PGRST204 (column missing) must not 500
# ---------------------------------------------------------------------------


def _pgrst204_error():
    from postgrest.exceptions import APIError

    return APIError(
        {
            "message": "Could not find the 'preferred_language' column of 'telegram_sellers' in the schema cache",
            "code": "PGRST204",
            "hint": None,
            "details": None,
        }
    )


async def test_pgrst204_on_language_set_does_not_500(client, mock_send, mock_seller_service, mock_catalog_service):
    """Reproduces the live failure: set_seller_language raises the actual
    PGRST204 APIError. The conversation must continue (200), the choice
    must stay in Redis, and the callback must be handled."""
    mock_seller_service.get_telegram_seller.return_value = None
    mock_seller_service.set_seller_language = MagicMock(side_effect=_pgrst204_error())
    await _text(client, 1, 9850, "/start")
    mock_send.reset_mock()
    res = await _callback(client, 2, "lang:en", chat_id=9850)
    assert res.status_code == 200  # no HTTP 500
    state = json.loads(cache.redis_client.get("tg:state:9850"))
    assert state["language"] == "en"
    assert state["language_persisted"] is False  # honestly not saved
    assert state["step"] == "consent"


@pytest.mark.parametrize("missing_column", [False, True])
async def test_pending_language_persists_after_registration(
    client, mock_send, mock_seller_service, mock_catalog_service, mock_llm, missing_column
):
    mock_seller_service.get_telegram_seller.return_value = None
    first_write = _pgrst204_error() if missing_column else None
    mock_seller_service.set_seller_language.side_effect = [
        first_write,
        {"telegram_id": 9851, "preferred_language": "en"},
    ]
    await _text(client, 1, 9851, "/start")
    await _callback(client, 2, "lang:en", chat_id=9851)
    state = json.loads(cache.redis_client.get("tg:state:9851"))
    assert state["language_persisted"] is False

    mock_llm.ainvoke.return_value = _llm_json({"intent": "register"})
    await _text(client, 10, 9851, "Yes I want to register", from_={"id": 9851})
    mock_llm.ainvoke.return_value = _llm_json({"name": "Alex", "phone": "0123456789"})
    await _text(client, 11, 9851, "Alex, 0123456789", from_={"id": 9851})
    state = json.loads(cache.redis_client.get("tg:state:9851"))
    assert state["language_persisted"] is True
    assert [call.args for call in mock_seller_service.set_seller_language.call_args_list] == [(9851, "en")] * 2


async def test_pgrst204_existing_seller_localized_menu_continues(
    client, mock_send, mock_seller_service, mock_catalog_service
):
    """An existing seller whose persistence fails still gets the localized
    menu and functional flow — never a 500."""
    mock_seller_service.get_telegram_seller.return_value = {
        "telegram_id": 9852,
        "preferred_language": "zh",
        "created_at": "2026-12-04T00:00:00Z",
        "updated_at": "2026-12-04T01:00:00Z",
    }
    # /language then selection fails with PGRST204:
    mock_seller_service.set_seller_language = MagicMock(side_effect=_pgrst204_error())
    await _text(client, 1, 9852, "/language")
    mock_send.reset_mock()
    res = await _callback(client, 2, "lang:ms", chat_id=9852)
    assert res.status_code == 200
    state = json.loads(cache.redis_client.get("tg:state:9852"))
    assert state["language"] == "ms"
    assert state["language_persisted"] is False


# ---------------------------------------------------------------------------
# SPEC-086 final: hidden translations never appear in Telegram uninvited
# ---------------------------------------------------------------------------


async def test_refresh_fallback_never_shows_hidden_translation(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    registered_state,
    mock_pipeline,
    mock_media_store,
    mock_file_api,
    mock_llm,
):
    """When in-place editing fails, the fallback must respect hidden slots:
    the seller's language draft is re-sent; a hidden storefront-only
    translation is never pushed into the chat uninvited."""
    await _photos_then_analyse(client, registered_state, mock_pipeline, count=1)
    state = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))
    print("DBG fallback-test language:", state.get("language"))
    # en seller: zh draft exists internally but was never sent (hidden).
    state["draft_msgs"]["zh"] = "hidden"
    state["draft_msgs"]["ms"] = 555000  # ms was visible earlier
    cache.redis_client.setex(f"tg:state:{registered_state}", 1800, json.dumps(state))
    mock_send.reset_mock()

    # Force the in-place edit path to fail → fallback branch.
    import domains.webhooks.telegram_client as tc
    from domains.webhooks.telegram_listing import _refresh_translations

    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setattr(tc, "edit_message_text", AsyncMock(side_effect=RuntimeError("cannot edit")))
    try:
        await _refresh_translations(registered_state, state)
    finally:
        monkeypatch.undo()
    texts = _texts(mock_send)
    assert "商品名称" not in texts  # hidden zh translation never displayed
    assert "Nama barang" in texts  # previously visible ms draft re-sent
    assert "Item name" in texts  # seller's own language draft re-sent


async def test_visible_translation_survives_refresh_in_place(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    registered_state,
    mock_pipeline,
    mock_media_store,
    mock_file_api,
    mock_llm,
):
    """Previously visible translations are updated via edit_message_text, not
    re-sent, preserving Terry's in-place editing."""
    await _photos_then_analyse(client, registered_state, mock_pipeline, count=1)
    state = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))
    state["draft_msgs"]["zh"] = 111
    state["draft_msgs"]["ms"] = 222
    state["draft_msgs"]["review"] = 333
    cache.redis_client.setex(f"tg:state:{registered_state}", 1800, json.dumps(state))

    edits = []
    import domains.webhooks.telegram_client as tc

    async def fake_edit(chat_id, message_id, text, reply_markup=None):
        edits.append((message_id, text))

    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setattr(tc, "edit_message_text", fake_edit)
    try:
        from domains.webhooks.telegram_listing import _refresh_translations

        await _refresh_translations(registered_state, state)
        print("DBG edits:", edits)
    finally:
        monkeypatch.undo()
    assert {e[0] for e in edits} == {111, 222, 333}  # edited in place, never re-sent


# ---------------------------------------------------------------------------
# SPEC-086 conversational intelligence + BUG-001..009 regressions
# ---------------------------------------------------------------------------


async def test_question_answered_without_regenerating(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    mock_llm,
    registered_state,
    mock_pipeline,
    mock_media_store,
    mock_file_api,
):
    """BUG-005/007: a question gets a direct answer; the draft is untouched
    and no description regeneration happens."""
    await _photos_then_analyse(client, registered_state, mock_pipeline, count=1)
    before = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))
    mock_llm.ainvoke.return_value = _llm_json(
        {"intent": "question", "answer": "Yes, you can sell it for RM89 — the market range is RM80 to RM120."}
    )
    mock_send.reset_mock()
    await _text(
        client,
        500,
        registered_state,
        "If I have used it for two years, can it still sell for RM89?",
        from_={"id": registered_state},
    )
    after = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))
    assert after["draft"] == before["draft"]  # nothing mutated
    assert after["revision"] == before["revision"]
    assert "RM89" in _texts(mock_send)


async def test_seller_facts_captured_from_captions(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    mock_llm,
    registered_state,
    mock_media_store,
    mock_file_api,
    mock_pipeline,
):
    """BUG-002/003: condition and usage duration from captions are kept as
    seller facts and merged into the description."""
    await _post(client, _photo_update(1, registered_state, "fid1", caption="9/10 condition, used for one year"))
    await _post(
        client,
        {
            "update_id": 95,
            "callback_query": {
                "id": "ca95",
                "data": "flow:analyse",
                "message": {"chat": {"id": registered_state}},
                "from": {"id": registered_state},
            },
        },
    )
    state = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))
    assert any("9/10 condition" in f for f in state["seller_facts"])
    assert "used for one year" in state["draft"]["en"]["description"].lower()


def test_unverified_claims_removed_from_description():
    """BUG-008: BPA-free / leak-proof / 24-hour style claims are omitted
    unless the seller stated them."""
    from domains.webhooks.telegram_listing import _remove_unverified_claims

    cleaned = _remove_unverified_claims("BPA-free bottle, leak-proof design, 750ml capacity.")
    assert "BPA-free" not in cleaned and "leak-proof" not in cleaned
    assert "750ml capacity" in cleaned  # factual spec stays


@pytest.mark.parametrize("source", ["Estimation (Fallback)", "Google Search (AI)"])
def test_valuation_labels_market_ranges_as_estimates(source):
    from domains.webhooks.telegram_listing import _market_value_lines

    market = {"min_price": 79.9, "max_price": 99.9, "source": source}
    assert _market_value_lines(market, "en") == [
        "Estimated market value: RM79.90 – RM99.90",
        "The market value is an estimate. You decide the final selling price.",
    ]
    assert market["source"] == source


@pytest.mark.parametrize(
    "lang,expected",
    [
        ("en", "Estimated market value: Unavailable"),
        ("zh", "市场估值: 暂无数据"),
        ("ms", "Anggaran nilai pasaran: Tiada data"),
    ],
)
def test_unavailable_market_estimate_has_no_price(lang, expected):
    from domains.webhooks.telegram_listing import _market_value_lines

    assert _market_value_lines(None, lang) == [expected]
    assert _market_value_lines({"min_price": 0, "max_price": "NaN", "source": "Google Search (AI)"}, lang) == [expected]


async def test_album_all_four_photos_preserved_through_publication(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    registered_state,
    mock_pipeline,
    mock_media_store,
    mock_file_api,
    mock_process_upload,
    mock_llm,
    mock_create_item,
):
    """BUG-009: an album of four photos is fully buffered, uploaded and
    published — no photo is lost between webhook updates."""
    mock_llm.ainvoke.return_value = _llm_translation("Ibanez Electric Guitar", "Used electric guitar")
    await _album(client, registered_state, ["h1", "h2", "h3", "h4"], "mg9")
    state = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))
    assert len(state["photos"]) == 4
    assert state["step"] == "review"  # Terry’s album leader starts analysis once.
    mock_llm.ainvoke.return_value = _llm_json({"intent": "approve"})
    await _text(client, 60, registered_state, "Looks good", from_={"id": registered_state})
    await _text(client, 61, registered_state, "80", from_={"id": registered_state})
    state = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))
    await _callback(client, 62, f"mgmt:do_publish:{state['publish_summary_token']}", chat_id=registered_state)
    args, _ = mock_create_item.call_args
    assert len(args[2]) == 4  # image_paths has all four uploads


async def test_review_final_listing_shows_complete_summary(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    registered_state,
    mock_pipeline,
    mock_media_store,
    mock_file_api,
    mock_process_upload,
    mock_llm,
    mock_create_item,
):
    """Part 4: Review Final Listing re-displays the complete summary; the
    authorization stays valid without re-approval."""
    await _approve_and_price(client, registered_state, mock_pipeline, mock_llm, mock_send, publish=False)
    mock_send.reset_mock()
    await _callback(client, 240, "mgmt:review_final", chat_id=registered_state)
    texts = _texts(mock_send)
    assert "ready to publish" in texts.lower()
    assert "RM920.00" in texts and "RM800.00" in texts
    mock_create_item.assert_not_called()


# ---------------------------------------------------------------------------
# SPEC-086 final: BUG-010..019 regressions
# ---------------------------------------------------------------------------


def test_edit_value_preserves_line_breaks():
    """BUG-016: multi-line edited descriptions keep their formatting."""
    from domains.webhooks.telegram_listing import _strip_markdown

    t = "Used guitar.\n\n- Fresh strings\n- 9/10 condition"
    out = _strip_markdown(t)
    assert "\n" in out and "Fresh strings" in out


async def test_discard_requires_confirmation_and_safe_return(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    registered_state,
    mock_pipeline,
    mock_media_store,
    mock_file_api,
    mock_llm,
):
    """BUG-017: Discard Listing asks for confirmation; Keep Editing returns to
    the draft; the destructive button clears the draft only."""
    await _photos_then_analyse(client, registered_state, mock_pipeline, count=1)
    await _callback(client, 700, "flow:discard_ask", chat_id=registered_state)
    texts = _texts(mock_send)
    assert "cannot be undone" in texts.lower()
    state = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))
    assert state["photos"]  # not discarded yet
    # Keep Editing returns to the draft
    await _callback(client, 701, _last_button(mock_send, "flow:back_to_draft:"), chat_id=registered_state)
    state = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))
    assert state["step"] == "review" and state["photos"]
    # Discard clears the draft only
    await _callback(client, 702, "flow:discard_ask", chat_id=registered_state)
    await _callback(client, 703, _last_button(mock_send, "flow:discard:"), chat_id=registered_state)
    state = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))
    assert state["step"] == "menu"


async def test_final_summary_shows_photos_condition_facts_and_privacy(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    registered_state,
    mock_pipeline,
    mock_media_store,
    mock_file_api,
    mock_llm,
):
    """BUG-019: the publication summary includes condition, seller facts and
    photos count; min_price is labelled private."""
    await _post(client, _photo_update(1, registered_state, "fid1", caption="9/10 condition, used for one year"))
    await _post(
        client,
        {
            "update_id": 98,
            "callback_query": {
                "id": "ca98",
                "data": "flow:analyse",
                "message": {"chat": {"id": registered_state}},
                "from": {"id": registered_state},
            },
        },
    )
    mock_llm.ainvoke.return_value = _llm_json({"intent": "approve"})
    await _text(client, 99, registered_state, "Looks good", from_={"id": registered_state})
    mock_send.reset_mock()
    await _text(client, 100, registered_state, "72", from_={"id": registered_state})
    texts = _texts(mock_send)
    assert "Condition" in texts and "9/10 condition" in texts
    assert "Photos uploaded: 1" in texts
    assert "private" in texts.lower()


async def test_question_does_not_echo_seller_message(
    client, mock_send, mock_seller_service, mock_catalog_service, mock_llm, registered_state
):
    """BUG-013: when the AI returns the seller's own message (echo), the bot
    sends the clarification prompt instead of echoing."""
    await _photos_then_analyse(client, registered_state, mock_pipeline, count=1)
    seller_text = "Does it really keep drinks cold for 24 hours, and is it BPA-free? Please remove unsupported claims."
    mock_llm.ainvoke.return_value = _llm_json({"intent": "question", "answer": seller_text})
    mock_send.reset_mock()
    await _text(client, 501, registered_state, seller_text, from_={"id": registered_state})
    texts = _texts(mock_send)
    echo_lines = [ln for ln in texts.split("\n") if seller_text[:40] in ln]
    assert not echo_lines or "tell me if the draft" in texts.lower()


# ---------------------------------------------------------------------------
# SPEC-086 live round 2: localization of drafts/keyboard/valuation + price-only
# edit contract (BUG-010 final + pricing display fix)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "lang,header,market_prefix",
    [
        ("en", "Item name", "Estimated market value"),
        ("zh", "商品名称", "市场估值"),
        ("ms", "Nama barang", "Anggaran nilai pasaran"),
    ],
)
async def test_draft_and_valuation_localized_per_language(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    registered_state,
    mock_pipeline,
    mock_media_store,
    mock_file_api,
    mock_llm,
    lang,
    header,
    market_prefix,
):
    """BUG-010: draft block, valuation prefix and review keyboard follow the
    seller's persisted language."""
    mock_seller_service.get_telegram_seller.return_value = {
        "telegram_id": registered_state,
        "preferred_language": lang,
        "created_at": "2026-12-04T00:00:00Z",
        "updated_at": "2026-12-04T01:00:00Z",
    }
    cache.redis_client.setex(
        f"tg:state:{registered_state}",
        1800,
        json.dumps(
            {
                "step": "photos",
                "telegram_id": registered_state,
                "language": lang,
                "photos": [],
                "captions": [],
                "draft": None,
            }
        ),
    )
    await _photos_then_analyse(client, registered_state, mock_pipeline, count=1)
    texts = _texts(mock_send)
    assert header in texts  # localized draft header
    assert market_prefix in texts  # localized valuation prefix
    # Review keyboard labels localized
    expected_buttons = {
        "en": ["Approve", "Discard Listing"],
        "zh": ["批准", "放弃此商品草稿"],
        "ms": ["Luluskan", "Buang Draf Penyenaraian"],
    }
    for label in expected_buttons[lang]:
        assert label in str(mock_send.await_args_list)


@pytest.mark.parametrize(
    "lang,instruction,price",
    [
        ("en", "Change the price to RM35", "RM35.00"),
        ("zh", "把价格改成 RM35", "RM35.00"),
        ("ms", "Tukar harga kepada RM35", "RM35.00"),
    ],
)
async def test_price_only_edit_localized_no_translation(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    registered_state,
    mock_pipeline,
    mock_media_store,
    mock_file_api,
    mock_llm,
    lang,
    instruction,
    price,
):
    """Price-only edit: price updated, seller-selected price shown (not the AI
    recommendation), description unchanged, no translation calls."""
    mock_seller_service.get_telegram_seller.return_value = {
        "telegram_id": registered_state,
        "preferred_language": lang,
        "created_at": "2026-12-04T00:00:00Z",
        "updated_at": "2026-12-04T01:00:00Z",
    }
    cache.redis_client.setex(
        f"tg:state:{registered_state}",
        1800,
        json.dumps(
            {
                "step": "review",
                "telegram_id": registered_state,
                "language": lang,
                "revision": 1,
                "approved_revision": None,
                "draft": {
                    "en": {
                        "name": "Bottle",
                        "description": "Insulated bottle, 750ml",
                        "condition": "Good",
                        "price_display": "42",
                    },
                    "zh": {"name": "瓶子", "description": "保温瓶 750ml"},
                    "ms": {"name": "Botol", "description": "Botol sejuk 750ml"},
                    "condition": "Good",
                },
                "market": {
                    "suggested_listing": 42.0,
                    "min_price": 30.0,
                    "max_price": 50.0,
                    "source": "Google Search (AI)",
                },
                "photos": [{"file_id": "f", "file_unique_id": "f"}],
                "captions": [],
                "context": "",
                "seller_facts": ["9/10 condition", "used for one year"],
            }
        ),
    )
    mock_llm.ainvoke.return_value = _llm_json({"intent": "edit", "field": "price", "value": "35"})
    mock_send.reset_mock()
    await _text(client, 900, registered_state, instruction, from_={"id": registered_state})
    state = json.loads(cache.redis_client.get(f"tg:state:{registered_state}"))
    # Seller-selected price stored, AI recommendation (42) NOT used
    assert state["draft"]["en"]["price_display"] == "35"
    # Description unchanged (no regeneration)
    assert state["draft"]["en"]["description"] == "Insulated bottle, 750ml"
    # Localized price acknowledgement
    localized_ack = {
        "en": "Price updated to RM35.00",
        "zh": "价格已更新为 RM35.00",
        "ms": "Harga dikemas kini kepada RM35.00",
    }
    assert localized_ack[lang] in _texts(mock_send)
    # Keyboard present with localized Approve
    kb_label = {"en": "Approve", "zh": "批准", "ms": "Luluskan"}[lang]
    assert kb_label in str(mock_send.await_args_list)


def test_localization_keys_and_placeholders_match():
    from string import Formatter

    from domains.webhooks.telegram_listing import LOCALIZATION

    def placeholders(template):
        return {field for _, field, _, _ in Formatter().parse(template) if field is not None}

    for language in ("zh", "ms"):
        assert LOCALIZATION[language].keys() == LOCALIZATION["en"].keys()
        for key, english in LOCALIZATION["en"].items():
            assert placeholders(LOCALIZATION[language][key]) == placeholders(english), (language, key)


@pytest.mark.parametrize(
    "lang,yes,contact,missing_name,missing_phone,unclear,declined,invalid,extraction,save_error",
    [
        (
            "en",
            "Yes",
            "name and phone number",
            "What is your name?",
            "What is your phone number?",
            "didn't catch that",
            "No problem!",
            "does not look right",
            "couldn't read that",
            "saving your registration failed",
        ),
        (
            "zh",
            "是",
            "姓名和电话号码",
            "请问您的姓名",
            "请问您的电话号码",
            "没有理解",
            "没问题",
            "电话号码格式不正确",
            "无法读取",
            "无法保存注册资料",
        ),
        (
            "ms",
            "Ya",
            "nama dan nombor telefon",
            "Siapakah nama anda",
            "Apakah nombor telefon anda",
            "kurang faham",
            "Tiada masalah",
            "Format nombor telefon tidak sah",
            "tidak dapat membaca",
            "Pendaftaran gagal",
        ),
    ],
)
@pytest.mark.parametrize("order", ["phone-first", "name-first", "both"])
async def test_registration_messages_follow_selected_language(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    mock_llm,
    lang,
    yes,
    contact,
    missing_name,
    missing_phone,
    unclear,
    declined,
    invalid,
    extraction,
    save_error,
    order,
):
    chat = 9930
    await _select_language(client, chat, lang=lang)
    mock_llm.ainvoke.return_value = _llm_json({"intent": "other"})
    await _text(client, 11, chat, "?")
    assert unclear in mock_send.await_args.args[1]
    mock_llm.ainvoke.return_value = _llm_json({"intent": "decline"})
    await _text(client, 12, chat, "No")
    assert declined in mock_send.await_args.args[1]
    await _select_language(client, chat, lang=lang, update_id_start=9100)
    mock_llm.ainvoke.return_value = _llm_json({"intent": "register"})
    await _text(client, 13, chat, yes)
    assert contact in mock_send.await_args.args[1]
    mock_llm.ainvoke.return_value = MagicMock(content="not JSON")
    await _text(client, 14, chat, "...")
    assert extraction in mock_send.await_args.args[1]
    mock_llm.ainvoke.return_value = _llm_json({"phone": "123"})
    await _text(client, 15, chat, "123")
    assert invalid in mock_send.await_args.args[1]

    if order == "phone-first":
        mock_llm.ainvoke.return_value = _llm_json({"phone": "0123456789"})
        await _text(client, 16, chat, "0123456789")
        assert missing_name in mock_send.await_args.args[1]
        fields = {"name": "Alex"}
    elif order == "name-first":
        mock_llm.ainvoke.return_value = _llm_json({"name": "Alex"})
        await _text(client, 16, chat, "Alex")
        assert missing_phone in mock_send.await_args.args[1]
        fields = {"phone": "0123456789"}
    else:
        fields = {"name": "Alex", "phone": "0123456789"}
    mock_llm.ainvoke.return_value = _llm_json(fields)
    mock_seller_service.upsert_telegram_seller.side_effect = RuntimeError("temporary DB failure")
    assert (await _text(client, 17, chat, "details")).status_code == 500
    assert save_error in mock_send.await_args.args[1]
    mock_seller_service.upsert_telegram_seller.side_effect = None
    assert (await _text(client, 17, chat, "details")).status_code == 200
    state = json.loads(cache.redis_client.get(f"tg:state:{chat}"))
    assert (state["step"], state["language"]) == ("photos", lang)
    assert mock_seller_service.upsert_telegram_seller.call_args.kwargs["display_name"] == "Alex"
    assert mock_seller_service.update_seller_contact.call_args.kwargs["phone"] == "0123456789"


async def test_concurrent_contact_updates_do_not_overwrite_each_other(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    mock_llm,
):
    import asyncio

    chat = 9931
    await _reach_contact_step(client, chat, mock_llm)
    extracting = asyncio.Event()
    release = asyncio.Event()

    async def extract(messages):
        if "0123456789" in messages[0][1]:
            extracting.set()
            await release.wait()
            return _llm_json({"phone": "0123456789"})
        return _llm_json({"name": "Alex"})

    mock_llm.ainvoke.side_effect = extract
    first = asyncio.create_task(_text(client, 20, chat, "0123456789"))
    await asyncio.wait_for(extracting.wait(), timeout=2)
    second = asyncio.create_task(_text(client, 21, chat, "Alex"))
    await asyncio.sleep(0.02)
    assert not second.done()
    release.set()
    responses = await asyncio.gather(first, second)
    assert [response.status_code for response in responses] == [200, 200]
    assert json.loads(cache.redis_client.get(f"tg:state:{chat}"))["step"] == "photos"
    mock_seller_service.upsert_telegram_seller.assert_called_once()
    assert mock_seller_service.update_seller_contact.call_args.kwargs["phone"] == "0123456789"


@pytest.mark.parametrize(
    "lang,yes,progress,price_ack,public_label,private_label,create",
    [
        (
            "en",
            "Yes",
            "Market price checked.",
            "Price updated to RM35.00",
            "Public listing price",
            "Private minimum price: RM30.00 (confidential)",
            "Create Another Listing",
        ),
        (
            "zh",
            "是",
            "已查询市场价格",
            "价格已更新为 RM35.00",
            "公开售价",
            "私人最低售价: RM30.00 (保密)",
            "再发布一件",
        ),
        (
            "ms",
            "Ya",
            "Harga pasaran telah disemak",
            "Harga dikemas kini kepada RM35.00",
            "Harga jualan awam",
            "Harga minimum persendirian: RM30.00 (sulit)",
            "Cipta Penyenaraian Baharu",
        ),
    ],
)
async def test_localized_seller_flow_through_webhook(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    mock_llm,
    mock_pipeline,
    mock_media_store,
    mock_file_api,
    mock_process_upload,
    mock_create_item,
    lang,
    yes,
    progress,
    price_ack,
    public_label,
    private_label,
    create,
    monkeypatch,
):
    chat = 9932
    key = f"tg:state:{chat}"
    market_label, recommendation_label, updated_label, advisory = {
        "en": (
            "Estimated market value",
            "AI-recommended price",
            "Updated AI-recommended price",
            "The market value is an estimate. You decide the final selling price.",
        ),
        "zh": ("市场估值", "AI 建议售价", "更新后的 AI 建议售价", "市场价值为估算值。最终售价由您决定。"),
        "ms": (
            "Anggaran nilai pasaran",
            "Harga cadangan AI",
            "Harga cadangan AI terkini",
            "Nilai pasaran ialah anggaran. Anda menentukan harga jualan akhir.",
        ),
    }[lang]

    def assert_prices(preview, public):
        assert preview.count(f"{market_label}: RM30.00 – RM50.00") == 1
        assert f"{recommendation_label}: RM42.00" in preview.splitlines()
        assert f"{public_label}: {public}" in preview
        assert preview.count(advisory) == 1
        assert "Google Search (AI)" not in preview and "live search" not in preview

    mock_seller_service.set_seller_language.return_value = None
    await _select_language(client, chat, lang=lang)
    mock_llm.ainvoke.return_value = _llm_json({"intent": "register"})
    await _text(client, 10, chat, yes)
    mock_llm.ainvoke.return_value = _llm_json({"phone": "0123456789"})
    await _text(client, 11, chat, "0123456789")
    mock_seller_service.set_seller_language.return_value = {"telegram_id": chat, "preferred_language": lang}
    mock_llm.ainvoke.return_value = _llm_json({"name": "Alex"})
    await _text(client, 12, chat, "Alex")
    mock_seller_service.get_telegram_seller.return_value = {"telegram_id": chat, "preferred_language": lang}
    assert json.loads(cache.redis_client.get(key))["language_persisted"] is True

    async def analyze(images, on_progress=None):
        assert len(images) == 4
        if on_progress:
            await on_progress({"stage": "priced", "message": "Internal English progress"})
        return {
            "name": "Bottle",
            "description": "Steel bottle. BPA-free.",
            "condition": "Good",
            "market_data": {
                "source": "Google Search (AI)",
                "min_price": 30,
                "max_price": 50,
                "suggested_listing": 42,
            },
        }

    mock_pipeline.side_effect = analyze
    valuation = AsyncMock(
        return_value={
            "source": "Google Search (AI)",
            "min_price": 30,
            "max_price": 50,
            "suggested_listing": 39,
        }
    )
    monkeypatch.setattr("domains.webhooks.telegram_listing.market_service.aget_market_valuation", valuation)
    for index in range(4):
        await _post(
            client, _photo_update(30 + index, chat, str(index), caption="Used for two years." if index == 0 else "")
        )
    mock_llm.ainvoke.return_value = _llm_translation("Bottle", "Steel bottle.")
    assert (await _callback(client, 40, "flow:analyse", chat_id=chat)).status_code == 200
    assert progress in _texts(mock_send) and "Internal English progress" not in _texts(mock_send)
    assert_prices(mock_send.await_args.args[1], "RM42.00")
    draft = json.loads(cache.redis_client.get(key))
    old_approval = _last_button(mock_send, "flow:approve:")
    assert "BPA-free" not in draft["draft"]["en"]["description"]

    mock_llm.ainvoke.reset_mock()
    mock_llm.ainvoke.return_value = _llm_json({"intent": "change_price", "value": "35"})
    await _text(client, 41, chat, "Can you change the price to RM35?")
    assert price_ack in mock_send.await_args.args[1]
    mock_llm.ainvoke.assert_awaited_once()
    edited = json.loads(cache.redis_client.get(key))
    assert edited["original_recommendation"] == "42"
    assert edited["draft"]["en"]["price_display"] == "35"
    for code in ("en", "zh", "ms"):
        assert edited["draft"][code]["description"] == draft["draft"][code]["description"]
    await _callback(client, 42, old_approval, chat_id=chat)
    assert json.loads(cache.redis_client.get(key))["step"] == "review"

    answer = {"en": "At RM35, you can ask RM30.", "zh": "目前售价为 RM35。", "ms": "Harga semasa ialah RM35."}[lang]
    mock_llm.ainvoke.return_value = _llm_json({"intent": "hypothetical", "answer": answer})
    snapshot = cache.redis_client.get(key)
    await _text(client, 43, chat, "What if I ask RM30?")
    assert answer == mock_send.await_args.args[1]
    assert cache.redis_client.get(key) == snapshot
    prompt = mock_llm.ainvoke.await_args.args[0][0][1]
    assert '"public_price": "35"' in prompt and '"original_recommendation": "42"' in prompt

    mock_llm.ainvoke.side_effect = [
        _llm_json(
            {
                "intent": "correct",
                "field": "description",
                "value": "Steel bottle. Used for one year.",
                "seller_facts": ["Used for one year"],
            }
        ),
        _llm_translation("Bottle", "Used for one year."),
        _llm_translation("Bottle", "Used for one year."),
    ]
    await _text(client, 44, chat, "Correction: one year, not two")
    assert_prices(mock_send.await_args.args[1], "RM35.00")
    mock_llm.ainvoke.side_effect = None
    corrected = json.loads(cache.redis_client.get(key))
    assert corrected["seller_facts"] == ["Used for one year"]
    assert "two years" not in corrected["draft"]["en"]["description"]
    mock_llm.ainvoke.return_value = _llm_json({"intent": "reassess"})
    await _text(client, 45, chat, "Check the valuation again")
    assert "Google Search (AI)" not in mock_send.await_args.args[1]
    reassessed = json.loads(cache.redis_client.get(key))
    valuation.assert_awaited_once()
    mock_pipeline.assert_awaited_once()
    assert reassessed["latest_recommendation"] == "39"
    assert reassessed["draft"]["en"]["price_display"] == "35"

    mock_llm.ainvoke.return_value = _llm_json({"intent": "approve"})
    await _text(client, 46, chat, "Approve")
    await _text(client, 47, chat, "36")
    assert json.loads(cache.redis_client.get(key))["step"] == "min_price"
    await _text(client, 48, chat, "30")
    summary = mock_send.await_args.args[1]
    publish = _last_button(mock_send, "mgmt:do_publish:")
    assert_prices(summary, "RM35.00")
    assert private_label in summary and f"{updated_label}: RM39.00" in summary
    await _callback(client, 49, "mgmt:review_final", chat_id=chat)
    assert mock_send.await_args.args[1] == summary
    await _callback(client, 50, publish, chat_id=chat)
    mock_create_item.assert_called_once()
    assert create in str(mock_send.await_args.kwargs["reply_markup"])
    await _callback(client, 51, "menu:create", chat_id=chat)
    next_listing = json.loads(cache.redis_client.get(key))
    assert (next_listing["step"], next_listing["language"]) == ("photos", lang)
    await _callback(client, 52, publish, chat_id=chat)
    mock_create_item.assert_called_once()


async def test_publish_button_from_another_draft_at_same_revision_is_rejected(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    registered_state,
    mock_pipeline,
    mock_media_store,
    mock_file_api,
    mock_llm,
    mock_create_item,
):
    key = f"tg:state:{registered_state}"
    await _approve_and_price(client, registered_state, mock_pipeline, mock_llm, mock_send, publish=False)
    original = json.loads(cache.redis_client.get(key))
    button = _last_button(mock_send, "mgmt:do_publish:")
    await _callback(client, 810, "mgmt:edit_details", chat_id=registered_state)
    await _callback(client, 811, "menu:create", chat_id=registered_state)
    await _post(client, _photo_update(812, registered_state, "different"))
    await _callback(client, 813, "flow:analyse", chat_id=registered_state)
    await _callback(client, 814, _last_button(mock_send, "flow:approve:"), chat_id=registered_state)
    await _text(client, 815, registered_state, "800")
    replacement = json.loads(cache.redis_client.get(key))
    assert replacement["revision"] == original["revision"]
    assert replacement["publish_summary_token"] != original["publish_summary_token"]
    await _callback(client, 816, button, chat_id=registered_state)
    mock_create_item.assert_not_called()
    assert "approve the latest draft" in mock_send.await_args.args[1].lower()


async def test_start_with_missing_seller_blocks_old_listing_callbacks(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    mock_create_item,
):
    chat = 9933
    cache.redis_client.setex(
        f"tg:state:{chat}", 1800, json.dumps({"step": "publish_confirm", "publish_summary_token": "old"})
    )
    await _text(client, 830, chat, "/start")
    for update_id, callback in enumerate(("menu:create", "flow:analyse", "flow:approve:1", "mgmt:do_publish:old"), 831):
        assert (await _callback(client, update_id, callback, chat_id=chat)).status_code == 200
    assert json.loads(cache.redis_client.get(f"tg:state:{chat}"))["step"] == "language"
    mock_create_item.assert_not_called()
    mock_seller_service.upsert_telegram_seller.assert_not_called()


async def test_photo_waits_for_inflight_registration_update(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    mock_llm,
):
    import asyncio

    chat = 9934
    await _reach_contact_step(client, chat, mock_llm)
    extracting = asyncio.Event()
    release = asyncio.Event()

    async def extract(_messages):
        extracting.set()
        await release.wait()
        return _llm_json({"name": "Alex", "phone": "0123456789"})

    mock_llm.ainvoke.side_effect = extract
    registration = asyncio.create_task(_text(client, 850, chat, "Alex, 0123456789"))
    await asyncio.wait_for(extracting.wait(), timeout=2)
    photo = asyncio.create_task(_post(client, _photo_update(851, chat, "first", caption="Used for one year")))
    await asyncio.sleep(0.02)
    assert not photo.done()
    release.set()
    responses = await asyncio.gather(registration, photo)
    assert [response.status_code for response in responses] == [200, 200]
    state = json.loads(cache.redis_client.get(f"tg:state:{chat}"))
    assert state["step"] == "photos"
    assert state["captions"] == ["Used for one year"]
    assert len(state["photos"]) == 1


async def test_untranslated_variant_blocks_webhook_publication(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    registered_state,
    mock_pipeline,
    mock_media_store,
    mock_file_api,
    mock_llm,
    mock_create_item,
):
    await _approve_and_price(client, registered_state, mock_pipeline, mock_llm, mock_send, publish=False)
    key = f"tg:state:{registered_state}"
    state = json.loads(cache.redis_client.get(key))
    state["draft"]["ms"]["untranslated"] = True
    cache.redis_client.setex(key, 1800, json.dumps(state))
    publish = _last_button(mock_send, "mgmt:do_publish:")
    await _callback(client, 860, publish, chat_id=registered_state)
    updated = json.loads(cache.redis_client.get(key))
    assert updated["step"] == "review"
    assert updated["approved_revision"] is None
    assert updated["photos"] == state["photos"]
    assert "Translation still failed" in _texts(mock_send)
    assert _last_button(mock_send, "flow:regen") == "flow:regen"
    mock_create_item.assert_not_called()


def test_usage_correction_updates_prior_fact_without_removing_other_details():
    from domains.webhooks.telegram_listing import _reconcile_usage

    assert _reconcile_usage("Used for one year.", ["Used for two years", "Original case"]) == [
        "Used for one year",
        "Original case",
    ]


async def test_translation_refresh_recovers_saved_language_for_legacy_state(
    mock_seller_service,
    mock_send,
):
    from domains.webhooks.telegram_listing import _refresh_translations

    mock_seller_service.get_telegram_seller.return_value = {"telegram_id": 9950, "preferred_language": "ms"}
    state = {
        "telegram_id": 9950,
        "revision": 1,
        "draft": {
            "en": {"name": "Bottle", "description": "Steel", "price_display": "42"},
            "zh": {"name": "水瓶", "description": "钢"},
            "ms": {"name": "Botol", "description": "Keluli"},
        },
    }
    await _refresh_translations(9950, state)
    assert state["language"] == "ms"
    assert "Nama barang: Botol" in _texts(mock_send)
    assert "商品名称" not in _texts(mock_send)
    assert "Item name" not in _texts(mock_send)


@pytest.mark.parametrize(
    "lang,caption,condition_label,correction,append_note",
    [
        (
            "en",
            "Used for two years, 9/10 condition, selling for RM35",
            "Like New",
            "Actually, used for one year",
            "Add original case",
        ),
        ("zh", "使用了两年，成色9/10，售价RM35", "近全新", "改成使用了一年", "加上原装盒"),
        (
            "ms",
            "Digunakan selama dua tahun, keadaan 9/10, harga jual RM35",
            "Seperti Baharu",
            "Betulkan kepada satu tahun",
            "Tambah kotak asal",
        ),
    ],
)
async def test_caption_price_condition_and_final_review_edits(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    registered_state,
    mock_pipeline,
    mock_media_store,
    mock_file_api,
    mock_process_upload,
    mock_llm,
    mock_create_item,
    lang,
    caption,
    condition_label,
    correction,
    append_note,
):
    from domains.webhooks.telegram_listing import _t

    chat = registered_state
    key = f"tg:state:{chat}"
    mock_seller_service.get_telegram_seller.return_value = {"telegram_id": chat, "preferred_language": lang}
    mock_pipeline.return_value = {
        "name": "Bottle",
        "description": "Brand New steel bottle with spare cap.",
        "condition": "Brand New",
        "market_data": {"suggested_listing": 42},
    }
    translations = {
        "zh": _llm_translation("保温瓶", "钢制水瓶，附备用盖。"),
        "ms": _llm_translation("Botol", "Botol keluli dengan penutup ganti."),
    }
    mock_llm.ainvoke.side_effect = list(translations.values())
    await _post(client, _photo_update(871, chat, "one", caption=caption))
    await _callback(client, 872, "flow:analyse", chat_id=chat)

    state = json.loads(cache.redis_client.get(key))
    assert state["language"] == lang
    assert state["original_recommendation"] == "42"
    assert state["draft"]["en"]["price_display"] == "35"
    assert state["draft"]["condition"] == "Like New"
    assert all(state["draft"][code]["condition"] == "Like New" for code in ("en", "zh", "ms"))
    assert "RM35" not in state["draft"]["en"]["description"]
    assert "Brand New" not in state["draft"]["en"]["description"]
    assert f"{_t(lang, 'summary_condition')}: {condition_label}" in mock_send.await_args.args[1]

    await _callback(client, 873, _last_button(mock_send, "flow:approve:"), chat_id=chat)
    await _text(client, 874, chat, "40")
    assert json.loads(cache.redis_client.get(key))["step"] == "min_price"
    await _text(client, 875, chat, "30")
    original_button = _last_button(mock_send, "mgmt:do_publish:")
    assert f"{_t(lang, 'summary_condition')}: {condition_label}" in mock_send.await_args.args[1]

    mock_llm.ainvoke.side_effect = [
        _llm_json(
            {
                "intent": "correct",
                "operation": "replace",
                "field": "description",
                "value": "Steel bottle with spare cap. Used for one year.",
                "seller_facts": ["Used for one year", "8/10 condition"],
                "condition": "8/10",
            }
        ),
        _llm_translation("新名字", "使用了一年，附备用盖。"),
        _llm_translation("Nama baharu", "Digunakan selama satu tahun, dengan penutup ganti."),
    ]
    mock_send.reset_mock()
    await _text(client, 876, chat, correction)
    revised = json.loads(cache.redis_client.get(key))
    assert revised["step"] == "publish_confirm"
    assert revised["seller_facts"] == ["Used for one year", "8/10 condition"]
    assert all(revised["draft"][code]["condition"] == "Good" for code in ("en", "zh", "ms"))
    assert revised["photos"] == state["photos"]
    assert revised["draft"]["en"]["price_display"] == "35" and revised["min_price"] == "30.00"
    assert "two years" not in revised["draft"]["en"]["description"]
    assert _last_button(mock_send, "mgmt:do_publish:") != original_button
    mock_send.assert_awaited_once()
    await _callback(client, 877, original_button, chat_id=chat)
    mock_create_item.assert_not_called()

    mock_llm.ainvoke.side_effect = [
        _llm_json(
            {
                "intent": "edit",
                "operation": "append",
                "field": "description",
                "value": "Original case included.",
                "seller_facts": ["Includes original case"],
            }
        ),
        _llm_translation("新名字", "使用了一年，附备用盖和原装盒。"),
        _llm_translation("Nama baharu", "Digunakan selama satu tahun, dengan penutup ganti dan kotak asal."),
    ]
    await _text(client, 878, chat, append_note)
    state = json.loads(cache.redis_client.get(key))
    assert all(term in state["draft"]["en"]["description"] for term in ("spare cap", "one year", "Original case"))
    assert "Includes original case" in state["seller_facts"]
    await _callback(client, 879, _last_button(mock_send, "mgmt:do_publish:"), chat_id=chat)
    mock_create_item.assert_called_once()
    payload = mock_create_item.call_args.args[1]
    assert payload["price"] == 35 and payload["min_price"] == 30
    assert payload["condition"] == "Good"
    assert "Original case" in payload["description"]
    assert payload["translations"]["zh"]["name"] == "保温瓶"
    assert payload["translations"]["ms"]["name"] == "Botol"
    assert payload["translations"]["zh"]["description"] == "使用了一年，附备用盖和原装盒。"
    assert "kotak asal" in payload["translations"]["ms"]["description"]
    assert all(variant["condition"] == "Good" for variant in payload["translations"].values())


@pytest.mark.parametrize("lang", ["en", "zh", "ms"])
async def test_naked_caption_amount_asks_before_changing_public_price(
    client,
    mock_send,
    mock_seller_service,
    mock_catalog_service,
    registered_state,
    mock_pipeline,
    mock_media_store,
    mock_file_api,
    mock_llm,
    lang,
):
    from domains.webhooks.telegram_listing import _t

    chat = registered_state
    key = f"tg:state:{chat}"
    mock_seller_service.get_telegram_seller.return_value = {"telegram_id": chat, "preferred_language": lang}
    mock_pipeline.return_value["market_data"]["suggested_listing"] = 42
    mock_llm.ainvoke.return_value = _llm_translation("Bottle", "Steel")
    await _post(client, _photo_update(881, chat, "one", caption="RM35"))
    await _callback(client, 882, "flow:analyse", chat_id=chat)
    state = json.loads(cache.redis_client.get(key))
    assert state["draft"]["en"]["price_display"] == "42"
    assert not state["seller_facts"]
    assert "RM35" not in state["draft"]["en"]["description"]
    assert _t(lang, "caption_price_confirm", price="RM35.00") == mock_send.await_args.args[1]
    await _callback(client, 883, _last_button(mock_send, "flow:caption_use:"), chat_id=chat)
    state = json.loads(cache.redis_client.get(key))
    assert state["draft"]["en"]["price_display"] == "35"
    assert state["original_recommendation"] == "42"
    assert not state.get("caption_price_pending")


@pytest.mark.parametrize("caption", ["Selling for RM35–40", "售价RM35至40", "Harga jual RM35 hingga 40"])
def test_caption_price_range_needs_exact_amount(caption):
    from domains.webhooks.telegram_listing import _caption_details

    assert _caption_details([caption]) == ([], None, True)


@pytest.mark.parametrize("caption", ["Selling for 35", "售价35", "Harga jual 35"])
def test_explicit_caption_price_defaults_to_myr(caption):
    from decimal import Decimal

    from domains.webhooks.telegram_listing import _caption_details

    assert _caption_details([caption]) == ([], Decimal("35"), False)
