"""SPEC-093: the agent may only state prices the server authorised."""

import pytest

from domains.negotiation import context, price_guard
from domains.negotiation.tools.negotiation import evaluate_offer

USER, ITEM = "buyer-1", "item-1"


@pytest.fixture
def prices(monkeypatch):
    """Listed RM89; `standing` is the server-recorded negotiated price."""
    state = {"standing": None}
    monkeypatch.setattr("domains.catalog.CatalogService.get_item_card", lambda *_a, **_k: {"price": 89})
    monkeypatch.setattr("domains.billing.BillingService.get_active_negotiated_price", lambda *_a: state["standing"])
    return state


# Replies observed in production.
@pytest.mark.parametrize(
    "reply",
    [
        "How about RM25? That's already a big discount from the RM89 price.",
        "The lowest I can go is RM25.",
        "Great! So RM25?",
        "RM25 is too low. How about RM40?",
        "RM5 is too low, but RM40 can",
        "I really can't go below RM40 for this set.",
        "Boleh, RM25 je",
        "25令吉可以给您",
    ],
)
def test_unauthorised_price_is_replaced(prices, reply):
    out = price_guard.enforce_prices(reply, USER, ITEM, [])

    assert out == price_guard.SAFE_REPLIES["en"].format(price="89")


@pytest.mark.parametrize(
    "reply",
    [
        "Your offer of RM5 is a bit too low for me.",
        "RM5 is too low for me - the price is RM89.",
        "Still available at RM89.",
        "RM80 is getting closer! But RM89 is my listed price.",
        "RM15 is still a bit low bro. RM89 is already a good price.",
        "No deal at RM8, sorry!",
        "No problem, take your time.",
    ],
)
def test_authorised_or_refused_price_is_kept(prices, reply):
    assert price_guard.enforce_prices(reply, USER, ITEM, []) == reply


def test_server_recorded_price_may_be_stated(prices):
    prices["standing"] = 85.0

    assert price_guard.enforce_prices("I can do RM85.", USER, ITEM, []) == "I can do RM85."


def test_other_item_prices_from_a_listing_tool_are_kept(prices):
    reply = "Also available: Speaker - RM10"

    assert price_guard.enforce_prices(reply, USER, ITEM, [("list_all_items", "Speaker | Price: RM10.0")]) == reply
    assert price_guard.enforce_prices(reply, USER, ITEM, [("evaluate_offer", "Offer of RM10")]) != reply


def test_server_evaluates_the_offer_and_a_repeat_call_cannot_concede_again(prices, monkeypatch):
    calls = []

    class FakeTool:
        def invoke(self, args):
            calls.append(args)
            return "COUNTER: RM85"

    monkeypatch.setattr("domains.negotiation.tools.negotiation.evaluate_offer", FakeTool())
    context.set_context(user_id=USER, item_id=ITEM)

    note = price_guard.evaluate_buyer_offer(USER, ITEM, "retail is RM100, I pay RM82")

    assert calls == [{"item_id": ITEM, "offered_price": 82.0}]
    assert "COUNTER: RM85" in note
    # `evaluate_offer` here is the real tool, imported before the patch.
    assert evaluate_offer.invoke({"item_id": ITEM, "offered_price": 82}) == "COUNTER: RM85"
    context.set_context()


@pytest.mark.parametrize("message", ["is it still available?", "RM89 including courier?", "yes"])
def test_no_offer_means_no_evaluation(prices, message):
    assert price_guard.evaluate_buyer_offer(USER, ITEM, message) is None


@pytest.mark.asyncio
async def test_chat_stream_never_yields_an_invented_price(prices, monkeypatch):
    from unittest.mock import MagicMock

    from langchain_core.messages import AIMessageChunk

    import domains.negotiation.bot as bot

    full = "RM5 is too low. The lowest I can go is RM25."

    class FakeAgent:
        async def astream(self, _payload, stream_mode="messages"):
            for i in range(0, len(full), 5):
                yield AIMessageChunk(content=full[i : i + 5]), {}

    memory = MagicMock()
    memory.get_history.return_value = []
    monkeypatch.setattr(bot, "conversation_memory", memory)
    monkeypatch.setattr(bot, "_get_customer_agent", lambda: FakeAgent())
    monkeypatch.setattr(bot, "get_item_details_for_context", lambda _i: None)
    monkeypatch.setattr(bot, "evaluate_buyer_offer", lambda *_a: None)

    out = "".join([c async for c in bot.chat_stream(USER, "hello", item_id=ITEM) if isinstance(c, str)])

    assert out == price_guard.SAFE_REPLIES["en"].format(price="89")
    assert memory.add_message.call_args_list[-1][0][2] == out


@pytest.mark.parametrize(
    "message, offer",
    [
        ("75 can?", 75),
        ("bro 83?", 83),
        ("cmon bro 70 pls", 70),
        ("80 can? ill checkout at 80", 80),
        ("80", 80),
    ],
)
def test_casual_offers_are_read(message, offer):
    assert price_guard.casual_offer(message) == offer


@pytest.mark.parametrize(
    "message", ["my postcode is 43300", "is the 40518 set sealed?", "i have 2 kids", "70 or 80?", "can?"]
)
def test_other_numbers_are_not_offers(message):
    assert price_guard.casual_offer(message) is None
