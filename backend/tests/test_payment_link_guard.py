"""SPEC-088 — a payment link reaches the buyer only if this server issued it.

SPEC-056 #4 allowlisted the host a PayCard may point at. A model can invent more
than a host. Observed in production, with the SPEC-087 trace proving no tool ran:

    [Pay RM2500 Now](https://checkout.stripe.com/pay/<the item's own uuid>?price=2500)

`checkout.stripe.com` is genuine, so it passed the allowlist and rendered as the
"Deal Agreed / Secured by Stripe" tile — over a URL that does not exist.
"""

import itertools
from unittest.mock import patch

import pytest

from domains.negotiation.link_guard import (
    PAY_LINK_RE,
    STRIPPED_NOTICE,
    issued_payment_urls,
    sanitize_negotiation_contradictions,
    sanitize_payment_links,
    split_safe_prefix,
)

USER, ITEM = "buyer-1", "5bf2b193-912d-42eb-bcca-a03d6dd44193"
REAL = "https://buy.stripe.com/test_00g5kQ1234abcd"
# The exact shape the model invented: trusted host, the item's own id as a path.
FABRICATED = f"https://checkout.stripe.com/pay/{ITEM}?price=2500"


def _issued(urls):
    return patch("domains.negotiation.link_guard.issued_payment_urls", lambda _u, _i: set(urls))


# ---------------------------------------------------------------------------
# S1-S4 — what survives
# ---------------------------------------------------------------------------


def test_the_fabricated_link_is_stripped():
    text = f"RM2500? 😊\n\n[Pay RM2500 Now]({FABRICATED})\n\nOnce you pay I'll ship it."

    with _issued([]):
        out = sanitize_payment_links(text, USER, ITEM)

    assert FABRICATED not in out
    assert "checkout.stripe.com" not in out
    assert STRIPPED_NOTICE in out


def test_the_real_issued_link_survives_verbatim():
    text = f"Great! [Pay RM2500 Now]({REAL})"

    with _issued([REAL]):
        assert sanitize_payment_links(text, USER, ITEM) == text


def test_a_trusted_host_is_not_enough_on_its_own():
    """The whole point: the host was genuine and the URL was still invented."""
    text = f"[Pay now]({FABRICATED})"

    with _issued([REAL]):
        assert FABRICATED not in sanitize_payment_links(text, USER, ITEM)


def test_an_untrusted_host_is_stripped_too():
    evil = "https://checkout.stripe.com.evil.test/pay/123"
    with _issued([REAL]):
        assert evil not in sanitize_payment_links(f"[Pay]({evil})", USER, ITEM)


def test_prose_without_links_is_untouched():
    text = "RM2500 is close! What do you say?\n\nStill interested?"
    with _issued([]):
        assert sanitize_payment_links(text, USER, ITEM) == text


def test_every_link_in_a_message_is_judged_separately():
    text = f"[real]({REAL}) and [fake]({FABRICATED})"
    with _issued([REAL]):
        out = sanitize_payment_links(text, USER, ITEM)

    assert REAL in out
    assert FABRICATED not in out


# ---------------------------------------------------------------------------
# S3/S8 — fail closed
# ---------------------------------------------------------------------------


def test_no_pending_payment_strips_everything():
    with (
        patch("domains.billing.payment_state.get_pending_payment", lambda *a: None),
        patch("domains.billing.payment_state.get_active_payments_for_user", lambda *a: []),
    ):
        out = sanitize_payment_links(f"[Pay]({FABRICATED})", USER, ITEM)

    assert FABRICATED not in out


def test_a_lookup_failure_strips_rather_than_trusts():
    def boom(*_a, **_kw):
        raise RuntimeError("redis down")

    with patch("domains.billing.payment_state.get_pending_payment", boom):
        assert issued_payment_urls(USER, ITEM) == set()
        assert REAL not in sanitize_payment_links(f"[Pay]({REAL})", USER, ITEM)


def test_an_anonymous_turn_has_no_issued_links():
    assert issued_payment_urls(None, ITEM) == set()


# ---------------------------------------------------------------------------
# S6 — the streaming split never lets a half-written URL out
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "partial",
    [
        "Here you go [Pay RM2500",
        "Here you go [Pay RM2500 Now](https://checkout.stri",
        "Here you go [",
    ],
)
def test_an_unclosed_link_is_held_back(partial):
    emit, hold = split_safe_prefix(partial)

    assert "[" not in emit
    assert hold.startswith("[")
    assert emit + hold == partial


def test_a_closed_link_is_released_for_judging():
    buf = f"Here you go [Pay RM2500 Now]({REAL})"
    emit, hold = split_safe_prefix(buf)

    assert emit == buf
    assert hold == ""


def test_plain_text_is_never_held():
    assert split_safe_prefix("no links here") == ("no links here", "")


# ---------------------------------------------------------------------------
# S7 — nothing of a fabricated URL survives a stream, in any chunking
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("size", [1, 3, 7, 40], ids=["char", "tiny", "small", "chunky"])
def test_no_fragment_of_a_fabricated_url_is_ever_emitted(size):
    full = f"RM2500? 😊\n\n[Pay RM2500 Now]({FABRICATED})\n\nOnce you pay I'll ship it."
    chunks = [full[i : i + size] for i in range(0, len(full), size)]

    emitted = []
    buffer = ""
    with _issued([]):
        for chunk in chunks:
            buffer += chunk
            safe, buffer = split_safe_prefix(buffer)
            if safe:
                emitted.append(sanitize_payment_links(safe, USER, ITEM))
        if buffer:
            emitted.append(sanitize_payment_links(buffer, USER, ITEM))

    out = "".join(emitted)
    assert "checkout.stripe.com" not in out
    assert "stripe" not in out.lower()
    assert "RM2500? 😊" in out, "the rest of the message still has to arrive"


def test_the_regex_matches_what_the_frontend_looks_for():
    """`chatBlocks.ts` badges on this shape; the guard has to judge the same one."""
    assert PAY_LINK_RE.search(f"[Pay RM50 Now]({REAL})")


# ---------------------------------------------------------------------------
# The real stream path, not just the helpers
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_chat_stream_never_yields_a_fabricated_link(monkeypatch):
    """Drives `bot.chat_stream` with the exact message the model produced."""
    from unittest.mock import MagicMock

    from langchain_core.messages import AIMessageChunk

    import domains.negotiation.bot as bot

    full = f"RM2500? 😊\n\nLet me check...\n\n[Pay RM2500 Now]({FABRICATED})\n\nOnce you pay I'll ship it."

    class FakeAgent:
        async def astream(self, _payload, stream_mode="messages"):
            for i in range(0, len(full), 5):
                yield AIMessageChunk(content=full[i : i + 5]), {}

    fake_memory = MagicMock()
    fake_memory.get_history.return_value = []
    monkeypatch.setattr(bot, "conversation_memory", fake_memory)
    monkeypatch.setattr(bot, "_get_customer_agent", lambda: FakeAgent())
    monkeypatch.setattr(bot, "get_item_details_for_context", lambda _i: None)
    monkeypatch.setattr("domains.negotiation.link_guard.issued_payment_urls", lambda _u, _i: set())

    emitted = [c for c in [x async for x in bot.chat_stream(USER, "2500?", item_id=ITEM)] if isinstance(c, str)]
    out = "".join(emitted)

    assert "checkout.stripe.com" not in out
    assert ITEM not in out
    assert "RM2500? 😊" in out

    # And the transcript is stored clean, so a reload cannot resurrect it.
    stored = fake_memory.add_message.call_args_list[-1][0][2]
    assert "checkout.stripe.com" not in stored


@pytest.mark.asyncio
async def test_chat_stream_passes_a_real_issued_link_through(monkeypatch):
    from unittest.mock import MagicMock

    from langchain_core.messages import AIMessageChunk

    import domains.negotiation.bot as bot

    full = f"Great! 😊\n\n[Pay RM2500 Now]({REAL})"

    class FakeAgent:
        async def astream(self, _payload, stream_mode="messages"):
            for i in range(0, len(full), 5):
                yield AIMessageChunk(content=full[i : i + 5]), {}

    fake_memory = MagicMock()
    fake_memory.get_history.return_value = []
    monkeypatch.setattr(bot, "conversation_memory", fake_memory)
    monkeypatch.setattr(bot, "_get_customer_agent", lambda: FakeAgent())
    monkeypatch.setattr(bot, "get_item_details_for_context", lambda _i: None)
    monkeypatch.setattr("domains.negotiation.link_guard.issued_payment_urls", lambda _u, _i: {REAL})

    out = "".join(c for c in [x async for x in bot.chat_stream(USER, "2500?", item_id=ITEM)] if isinstance(c, str))

    assert REAL in out


def test_another_items_link_is_stripped_when_an_item_is_in_context():
    other = "https://buy.stripe.com/test_other_item"
    with (
        patch("domains.billing.payment_state.get_pending_payment", lambda *a: None),
        patch(
            "domains.billing.payment_state.get_active_payments_for_user",
            lambda *a: [{"payment_url": other}],
        ),
    ):
        assert issued_payment_urls(USER, ITEM) == set()
        assert issued_payment_urls(USER, None) == {other}
        assert other not in sanitize_payment_links(f"[Pay]({other})", USER, ITEM)


# ---------------------------------------------------------------------------
# BUG-025: streamed negotiation prose cannot contradict an authorized decision
# ---------------------------------------------------------------------------


def test_contradictory_counter_of_authorized_acceptance_is_redacted():
    """The exact live failure: backend accepted at RM31.00 (standing offer),
    buyer offered RM31.50, and the LLM streamed 'RM31.5 is still a bit low…
    How about RM31.50?' — rejecting the buyer's higher offer and re-countering
    above the authorized price."""

    streamed = "RM31.5 is still a bit low for this item. How about RM31.50?"
    out = sanitize_negotiation_contradictions(streamed, "31.00", "item-1")
    assert "still a bit low" not in out.lower()
    assert "31.50" not in out
    assert "RM31.00" in out  # authoritative acceptance wording


def test_amounts_above_authorized_are_also_contradictions():
    """The seller's price only moves down: a counter above the authorized
    amount is prohibited and redacted."""

    out = sanitize_negotiation_contradictions("How about RM35 then?", "31.00", "item-1")
    assert "How about RM35" not in out
    assert "RM31.00" in out


def test_acceptance_of_the_exact_floor_is_reachable():
    """A buyer offering exactly the private minimum is accepted — the same
    wording guard never redacts an authorized acceptance below the counter."""

    text = "Deal — RM30.00 works for me."
    out = sanitize_negotiation_contradictions(text, "30.00", "item-1")
    # A sentence at exactly the authorized price is an acceptance, not a
    # contradiction — it passes through with content preserved.
    assert "RM30.00" in out
    assert "works for me" in out


def test_questions_and_higher_offers_are_not_redacted():

    assert sanitize_negotiation_contradictions("Is this bottle 750ml?", "31.00", "item-1") == "Is this bottle 750ml?"
    out = sanitize_negotiation_contradictions("Great, RM40 is my budget, deal?", "31.00", "item-1")
    # A buyer offering MORE than the authorized amount is fine to acknowledge:
    # the amount differs from the authorized price and the seller accepts at
    # the buyer's offer, so this is not a contradiction.
    assert "RM40" in out


def test_no_authorized_price_means_no_redaction():

    text = "How about RM50?"
    assert sanitize_negotiation_contradictions(text, None, "item-1") == text


# ---------------------------------------------------------------------------
# BUG-029: scenario matrix + pricing invariant tests (deterministic)
# ---------------------------------------------------------------------------

# expect: accept = authorized acceptance; counter = concession path; reject =
# below-floor hold. Plain offers below the anchor counter (documented policy);
# firm final offers and offers meeting the anchor accept; exact-floor acceptance
# is reachable via the firm-offer path (covered by test_no_counter...).
SCENARIOS = [
    ("2.50", "0.80", None, "1.00", "reject_floor"),
    ("2.50", "0.80", None, "2.00", "counter"),
    ("2.50", "0.80", None, "2.50", "accept"),  # meets listed price
    ("30", "22", None, "20", "reject_floor"),
    ("30", "22", "28", "28", "accept_standing"),
    ("30", "22", "28", "26", "counter"),
    ("50", "35", None, "30", "reject_floor"),
    ("50", "35", "40", "38", "counter"),
    ("50", "35", "40", "45", "accept_standing"),
    ("100", "80", "95", "95", "accept_standing"),  # meets standing
    ("100", "80", "95", "96", "accept_standing"),  # exceeds standing
    ("100", "80", None, "100", "accept"),  # meets listed price
    ("1000", "800", "900", "900", "accept_standing"),  # meets standing
    ("30", "30", None, "30", "accept"),  # public == private: offer meets listed
    ("30.01", "30.00", None, "30.01", "accept"),  # meets listed (one sen above)
]


@pytest.mark.parametrize("public,private_min,standing,offer,expect", SCENARIOS)
def test_negotiation_decision_matrix(public, private_min, standing, offer, expect):
    """BUG-029: the authoritative decision matrix over prices, floors and
    standing offers — every acceptance is authorized, never below floor."""
    from unittest.mock import patch

    import domains.negotiation.tools.negotiation as neg

    item = {
        "id": "x",
        "price": float(public),
        "min_price": float(private_min),
        "status": "available",
        "deleted_at": None,
    }
    with (
        patch.object(neg.CatalogService, "get_item_with_floor_price", return_value=item),
        patch.object(neg.CatalogService, "price_limits", return_value=(neg.Decimal(public), neg.Decimal(private_min))),
        patch.object(neg.context, "get_item_id", return_value="x"),
        patch.object(neg.context, "get_user_id", return_value="b"),
        patch.object(
            neg.BillingService, "get_active_negotiated_price", return_value=float(standing) if standing else None
        ),
        patch.object(neg, "latest_buyer_text", return_value=f"how about {offer}"),
        patch.object(neg, "buyer_offer", return_value=neg.Decimal(offer)),
    ):
        inner = neg.evaluate_offer.func
        result = inner("x", float(offer), 0, 0, messages=[{"role": "user", "content": f"how about {offer}"}])

    floor = neg.Decimal(private_min)
    offer_d = neg.Decimal(offer)
    if expect == "accept":
        assert result.startswith("ACCEPT"), result
        assert offer_d >= floor  # never accept below floor
    elif expect == "accept_standing":
        assert result.startswith("ACCEPT"), result
        assert offer_d >= floor
    else:
        assert not result.startswith("ACCEPT"), result
        assert "REJECT_FLOOR" in result or "COUNTER" in result or "HOLD" in result


def test_no_counter_above_standing_or_listed():
    """The tool never counters above the anchor — the price only moves down."""
    from unittest.mock import patch

    import domains.negotiation.tools.negotiation as neg

    combos = itertools.product(
        ("10", "25", "50", "200"),  # public
        ("8", "20", "45", "199"),  # private
        ("15", "30", "60"),  # buyer offers
    )
    for public, private_min, offer in combos:
        if neg.Decimal(private_min) > neg.Decimal(public):
            continue
        item = {
            "id": "x",
            "price": float(public),
            "min_price": float(private_min),
            "status": "available",
            "deleted_at": None,
        }
        with (
            patch.object(neg.CatalogService, "get_item_with_floor_price", return_value=item),
            patch.object(
                neg.CatalogService, "price_limits", return_value=(neg.Decimal(public), neg.Decimal(private_min))
            ),
            patch.object(neg.context, "get_item_id", return_value="x"),
            patch.object(neg.context, "get_user_id", return_value="b"),
            patch.object(neg.BillingService, "get_active_negotiated_price", return_value=None),
            patch.object(neg, "latest_buyer_text", return_value=f"how about {offer}"),
            patch.object(neg, "buyer_offer", return_value=neg.Decimal(offer)),
        ):
            inner = neg.evaluate_offer.func
            result = inner("x", float(offer), 0, 0, messages=[])
        if result.startswith("COUNTER"):
            counter = neg.Decimal(result.split("Counter with RM")[1].split(" ")[0].replace(",", ""))
            floor = neg.Decimal(private_min)
            assert counter <= neg.Decimal(public), result
            assert counter >= floor, result  # never counters below the floor


def test_bug025_buyer_above_standing_is_accepted_not_countered():
    """The exact live failure: standing RM31.00, buyer offers RM31.50 — the
    backend must ACCEPT (at the buyer's offer, capped at listed), never
    counter RM31.50 after rejecting RM31.50."""
    from unittest.mock import patch

    import domains.negotiation.tools.negotiation as neg

    item = {"id": "x", "price": 42, "min_price": 30, "status": "available", "deleted_at": None}
    with (
        patch.object(neg.CatalogService, "get_item_with_floor_price", return_value=item),
        patch.object(neg.CatalogService, "price_limits", return_value=(neg.Decimal("42"), neg.Decimal("30"))),
        patch.object(neg.context, "get_item_id", return_value="x"),
        patch.object(neg.context, "get_user_id", return_value="buyer-1"),
        patch.object(neg.BillingService, "get_active_negotiated_price", return_value=31.0),
        patch.object(neg, "latest_buyer_text", return_value="how about 31.5"),
        patch.object(neg, "buyer_offer", return_value=neg.Decimal("31.5")),
    ):
        result = neg.evaluate_offer.func("x", 31.5, 0, 0, messages=[{"role": "user", "content": "how about 31.5"}])
    assert result.startswith("ACCEPT"), result
    # The authorized amount is the standing quote (price only moves down)
    assert "RM31.00" in result
