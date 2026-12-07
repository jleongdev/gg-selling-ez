import asyncio
import contextlib
from unittest.mock import AsyncMock, MagicMock

import pytest

from core.notifications import notification_broker
from domains.negotiation.routes import notifications_stream


@pytest.mark.asyncio
async def test_notifications_stream_requires_auth(client):
    """What authorises the stream lives in tests/test_sse_stream_auth.py."""
    res = await client.get("/chat/notifications/stream")
    assert res.status_code == 401


@pytest.mark.asyncio
async def test_resolving_the_session_does_not_block_the_event_loop(monkeypatch):
    """Resolving the session cookie is a Redis round trip, and redis-py is synchronous.

    Run on the event loop it would freeze every other request on this worker for
    the length of that round trip — the real ceiling on concurrent users. This
    asserts the loop keeps ticking while the lookup is in flight. (The credential
    has changed twice — Supabase `get_user`, then an SSE ticket, now the session
    cookie — but the property being defended is the same one, so the test moves
    with it.)
    """
    import time

    from core.env import USER_COOKIE_NAME
    from domains.identity.auth_middleware import verify_user_token

    def slow_resolve(_sid):
        time.sleep(0.2)
        return "user-sse-slow"

    monkeypatch.setattr("domains.identity.auth_middleware.resolve_user_id", slow_resolve)
    monkeypatch.setattr("domains.identity.auth_middleware._is_user_banned", lambda _uid: False)

    mock_request = MagicMock()
    mock_request.headers = {}
    mock_request.cookies = {USER_COOKIE_NAME: "a-session-id"}
    mock_request.query_params = {}
    mock_request.is_disconnected = AsyncMock(return_value=False)

    ticks = 0

    async def ticker():
        nonlocal ticks
        while True:
            await asyncio.sleep(0.01)
            ticks += 1

    beat = asyncio.create_task(ticker())
    try:
        user_id = await verify_user_token(mock_request)
        response = await notifications_stream(mock_request, user_id)
    finally:
        beat.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await beat

    assert response.status_code == 200
    # A blocked loop would leave this at 0.
    assert ticks > 5

    # Nothing is subscribed until the body is actually iterated, so a client
    # that vanishes after the handshake leaks neither a queue nor a channel.
    assert notification_broker.has_subscribers("user-sse-slow") is False

    gen = response.body_iterator
    assert await gen.__anext__() == "retry: 1000\n: connected\n\n"
    assert notification_broker.has_subscribers("user-sse-slow") is True

    await gen.aclose()
    assert notification_broker.has_subscribers("user-sse-slow") is False


async def test_stream_closes_itself_before_the_platform_timeout(monkeypatch):
    """SPEC-090: Vercel kills a function at 300 s and logs an error. The stream
    ends first, unsubscribes, and the client's EventSource reconnects."""
    import core.notifications as notifications
    from core.notifications import notification_broker, sse_stream

    monkeypatch.setattr(notifications, "SSE_MAX_SECONDS", 0)
    request = MagicMock()
    request.is_disconnected = AsyncMock(return_value=False)

    chunks = [chunk async for chunk in sse_stream("user-sse-deadline", request).body_iterator]

    assert chunks == ["retry: 1000\n: connected\n\n"]
    assert notification_broker.has_subscribers("user-sse-deadline") is False
