"""Telegram conversation state in Redis (SPEC-081).

Stores onboarding/flow state per chat with a TTL so Vercel serverless
functions stay stateless. Uses the shared `core.cache.redis_client`, which is
a sync `redis.from_url` client (or the sync in-memory test double); its calls
run on the event loop. State calls here are small and rare (a few per
Telegram update), so this matches the existing core.cache usage pattern.
"""

from __future__ import annotations

import asyncio
import json
import uuid
from contextlib import asynccontextmanager
from typing import Any

from core.cache import redis_client

STATE_TTL_SECONDS = 1800  # 30 minutes of inactivity expires the draft state
SEEN_PROCESSING_TTL_SECONDS = 600  # in-flight claim window
SEEN_DONE_TTL_SECONDS = 86400  # longer than Telegram's retry window


def _key(chat_id: int | str) -> str:
    return f"tg:state:{chat_id}"


def _seen_key(update_id: int | str) -> str:
    return f"tg:seen:{update_id}"


def _await_result(value: Any) -> Any:
    """Await an awaitable result, pass anything else through."""
    if asyncio.iscoroutine(value):
        return value
    return None


async def _call(method: str, *args, **kwargs) -> Any:
    result = getattr(redis_client, method)(*args, **kwargs)
    if asyncio.iscoroutine(result):
        return await result
    return result


async def get_state(chat_id: int | str) -> dict | None:
    raw = await _call("get", _key(chat_id))
    if not raw:
        return None
    try:
        return json.loads(raw)
    except (TypeError, ValueError):
        return None


async def set_state(chat_id: int | str, state: dict) -> None:
    await _call("setex", _key(chat_id), STATE_TTL_SECONDS, json.dumps(state))


async def delete_state(chat_id: int | str) -> None:
    await _call("delete", _key(chat_id))


async def claim_update(update_id: int | str) -> bool:
    """Claim an update id. True when this delivery may process it."""
    acquired = await _call("set", _seen_key(update_id), "processing", ex=SEEN_PROCESSING_TTL_SECONDS, nx=True)
    return bool(acquired)


async def mark_update_done(update_id: int | str) -> None:
    await _call("setex", _seen_key(update_id), SEEN_DONE_TTL_SECONDS, "done")


async def release_update(update_id: int | str) -> None:
    """Release a processing claim so Telegram's retry is handled again."""
    await _call("delete", _seen_key(update_id))


@asynccontextmanager
async def conversation_turn(chat_id: int):
    """Serialize state changes across workers while leaving album buffering concurrent."""
    key = f"tg:turn:{chat_id}"
    token = uuid.uuid4().hex
    deadline = asyncio.get_running_loop().time() + 5
    while not await _call("set", key, token, nx=True, ex=SEEN_PROCESSING_TTL_SECONDS):
        if asyncio.get_running_loop().time() >= deadline:
            raise TimeoutError("Telegram conversation is busy")
        await asyncio.sleep(0.05)
    try:
        yield
    finally:
        await _call(
            "eval",
            "if redis.call('get', KEYS[1]) == ARGV[1] then return redis.call('del', KEYS[1]) end return 0",
            1,
            key,
            token,
        )
