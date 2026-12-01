"""Cloud ILMU AI request timeout, retry, and concurrency bounds."""

import asyncio
import os
import sys
from types import SimpleNamespace

import pytest

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from domains.negotiation.llm_factory import current_provider, llm_session


@pytest.fixture(autouse=True)
def _clean_provider_context():
    token = current_provider.set(None)
    yield
    current_provider.reset(token)


@pytest.fixture
def ilmu_env(monkeypatch):
    monkeypatch.setenv("ILMU_API_KEY", "test-ilmu-api-key")
    monkeypatch.setenv("ILMU_BASE_URL", "https://api.ilmu.ai/v1")
    monkeypatch.setenv("ILMU_MODEL", "ilmu-v3.1")


@pytest.fixture(autouse=True)
def _clear_model_cache():
    import domains.negotiation.llm_factory as factory

    factory._model_cache.clear()
    yield
    factory._model_cache.clear()


def test_ilmu_model_is_built_with_an_explicit_request_timeout(ilmu_env):
    from domains.negotiation.llm_factory import ILMU_REQUEST_TIMEOUT, _build_ilmu_model

    model = _build_ilmu_model(temperature=0.7)

    assert model.request_timeout == ILMU_REQUEST_TIMEOUT
    assert model.request_timeout is not None
    assert model.request_timeout > 0


def test_ilmu_model_is_built_with_bounded_retries(ilmu_env):
    from domains.negotiation.llm_factory import ILMU_MAX_RETRIES, _build_ilmu_model

    model = _build_ilmu_model(temperature=0.7)

    assert model.max_retries == ILMU_MAX_RETRIES
    assert 1 <= ILMU_MAX_RETRIES <= 3


def test_ilmu_concurrency_cap_is_configured():
    from domains.negotiation.llm_factory import ILMU_MAX_CONCURRENCY

    assert ILMU_MAX_CONCURRENCY >= 1


@pytest.mark.asyncio
async def test_turns_beyond_the_cap_wait_their_turn(ilmu_env, monkeypatch):
    import domains.negotiation.llm_factory as factory

    monkeypatch.setattr(factory, "_cloud_semaphore_instance", asyncio.Semaphore(2))

    started = []
    release = asyncio.Event()

    async def turn(name):
        async with llm_session():
            started.append(name)
            await release.wait()

    tasks = [asyncio.create_task(turn(i)) for i in range(3)]
    await asyncio.sleep(0.05)

    assert len(started) == 2

    release.set()
    await asyncio.gather(*tasks)
    assert len(started) == 3


@pytest.mark.asyncio
async def test_the_cap_is_released_when_a_turn_raises(ilmu_env, monkeypatch):
    import domains.negotiation.llm_factory as factory

    semaphore = asyncio.Semaphore(1)
    monkeypatch.setattr(factory, "_cloud_semaphore_instance", semaphore)

    with pytest.raises(RuntimeError):
        async with llm_session():
            raise RuntimeError("turn exploded")

    assert not semaphore.locked()

    async with llm_session():
        pass
    assert not semaphore.locked()


@pytest.mark.asyncio
async def test_a_timed_out_turn_releases_the_permit(ilmu_env, monkeypatch, client, patch_supabase, fake_supabase):
    import domains.negotiation.bot as bot_module
    import domains.negotiation.llm_factory as factory
    import domains.negotiation.routes as chat_routes

    semaphore = asyncio.Semaphore(1)
    monkeypatch.setattr(factory, "_cloud_semaphore_instance", semaphore)

    async def _fake_verify(_request):
        return "u-timeout"

    monkeypatch.setattr(chat_routes, "verify_user_token", _fake_verify)
    monkeypatch.setattr(chat_routes, "check_rate_limit", lambda *a, **k: True)
    monkeypatch.setattr(chat_routes, "check_ai_token_limit", lambda *a, **k: (True, 0))
    monkeypatch.setattr(chat_routes, "get_rate_limit_remaining", lambda *a, **k: 9)
    monkeypatch.setattr(chat_routes, "track_ai_tokens", lambda *a, **k: None)
    monkeypatch.setattr(chat_routes, "CHAT_TURN_DEADLINE_SECONDS", 0.15)
    patch_supabase("domains.negotiation.routes", admin=fake_supabase)
    (fake_supabase.table.return_value.select.return_value.eq.return_value.execute.return_value) = SimpleNamespace(
        data=[]
    )

    import domains.billing.fulfillment as fulfillment

    monkeypatch.setattr(fulfillment, "broadcast_to_chat", lambda *a, **k: None)

    async def hanging_turn(user_id, message, item_id=None, files=None):
        async with llm_session() as provider:
            yield {"provider": provider.as_metadata()}
            await asyncio.sleep(30)

    monkeypatch.setattr(bot_module, "chat_stream", hanging_turn)

    resp = await client.post(
        "/chat/stream",
        json={"user_id": "u-timeout", "message": "hi"},
        headers={"Authorization": "Bearer t"},
    )
    assert "data-turn-timeout" in resp.text
    assert not semaphore.locked()
