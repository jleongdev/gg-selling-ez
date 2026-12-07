import math
from decimal import ROUND_HALF_UP, Decimal
from typing import Annotated

from langchain_core.tools import tool
from langgraph.prebuilt import InjectedState

from core import cache, connector
from core.logger import logger
from core.money import SEN, positive_myr
from domains.billing import BillingService
from domains.catalog import CatalogService
from domains.negotiation import context
from domains.negotiation.config import (
    COUNTER_CONCESSION_RATIO,
    COUNTER_STEP_RM,
    DISCOUNT_SCORING_GUIDE,
    MAX_BARGAIN_ROUNDS_AT_FLOOR,
)
from domains.negotiation.offer_text import buyer_offer, is_firm_offer, latest_buyer_text

# Hard upper bound on buyer-earned extra discounts (SPEC-116 / SEC-18).
# The scoring guide only awards 0%, 5%, or 10%; clamping in code prevents
# prompt injection from supplying 100% and forcing acceptance at the floor.
MAX_EXTRA_DISCOUNT_PERCENT = 10.0


def _round_to_step(value: Decimal, step: Decimal) -> Decimal:
    """Round `value` to the nearest multiple of `step`, halves rounding up.

    Keeps every price the agent *quotes* on a natural marketplace increment
    (RM5 by default) so a counter reads as "RM90", never "RM89.50" (SPEC-047).
    """
    if step <= 0:
        return value
    return (value / step).to_integral_value(rounding=ROUND_HALF_UP) * step


@tool
def assess_discount_eligibility(buyer_reason: str) -> str:
    """
    Assess if a buyer's reason for requesting a discount is genuine and deserving.
    Use your judgment to evaluate sincerity, relevance, and impact.

    Args:
        buyer_reason: The buyer's stated reason for wanting a discount

    Returns:
        Assessment with recommended discount percentage (0%, 5%, or 10%)
    """
    logger.info(f"assess_discount_eligibility reason={buyer_reason!r}")

    return f"""
Use this guide to assess the buyer's reason:
{DISCOUNT_SCORING_GUIDE}

Buyer's reason: "{buyer_reason}"

Provide your assessment:
1. SINCERITY score (1-10):
2. RELEVANCE score (1-10):
3. IMPACT score (1-10):
4. Average score:
5. Recommended extra discount: 0%, 5%, or 10%
"""


@tool
def evaluate_offer(
    item_id: str,
    offered_price: float,
    extra_discount_percent: float = 0,
    current_price: float = 0,
    messages: Annotated[list | None, InjectedState("messages")] = None,
) -> str:
    """
    Evaluate a buyer's price offer against the item's minimum acceptable price.

    Args:
        item_id: The item being negotiated
        offered_price: The price the buyer is offering
        extra_discount_percent: Extra discount earned via assess_discount_eligibility (0, 5, or 10)
        current_price: The LOWEST price you (the seller) have already offered or agreed to
            earlier in THIS conversation. Pass 0 (or omit) if you have not yet made any
            counter-offer below the listed price. A negotiation can only move DOWN: the
            counter will never be higher than this value once you've committed to it.

    Returns:
        Recommendation on whether to accept, counter, or reject the offer
    """
    # SPEC-116 / SEC-18: reject non-finite offers and clamp extra_discount_percent
    # before any arithmetic so prompt injection cannot force acceptance at floor
    # or trigger NaN/Inf edge cases.
    try:
        offer = positive_myr(offered_price)
    except ValueError:
        return "ERROR: Invalid offer price."
    buyer_text = latest_buyer_text(messages) if messages is not None else ""
    if messages is not None and buyer_offer(buyer_text) != offer:
        return "CLARIFY: Ask the buyer for one clear offer amount. Do not accept, counter, or create checkout."

    if not math.isfinite(extra_discount_percent) or extra_discount_percent < 0:
        extra_discount_percent = 0.0
    elif extra_discount_percent > MAX_EXTRA_DISCOUNT_PERCENT:
        extra_discount_percent = MAX_EXTRA_DISCOUNT_PERCENT

    context_item_id = context.get_item_id()
    if messages is not None:
        if not context_item_id or not context.get_user_id():
            return "Cannot evaluate without an identified buyer and item."
        item_id = context_item_id

    # Service role is required because `min_price` is revoked from anon/authenticated (SPEC-036).
    item = CatalogService.get_item_with_floor_price(item_id, supabase_client=connector.admin_supabase)

    if not item and context_item_id and item_id != context_item_id:
        logger.info(f"evaluate_offer lookup failed for item_id={item_id!r}, falling back to context={context_item_id}")
        item_id = context_item_id
        item = CatalogService.get_item_with_floor_price(item_id, supabase_client=connector.admin_supabase)

    if not item:
        logger.info(f"evaluate_offer item not found item_id={item_id!r}")
        return "Cannot evaluate - item not found."

    if item.get("deleted_at") or item.get("status", "available" if messages is None else None) != "available":
        return "Cannot evaluate - item is no longer available."
    try:
        listed_price, min_price = CatalogService.price_limits(item)
    except ValueError:
        return "Cannot evaluate - pricing could not be verified."

    discount_amount = listed_price * Decimal(str(extra_discount_percent)) / 100
    adjusted_threshold = max(listed_price - discount_amount, min_price)

    # Resolve standing price from server state (SPEC-084) so counters stay monotonic
    # across turns and ignore LLM-supplied current_price overrides (SPEC-116 / SEC-18).
    user_id = context.get_user_id()

    standing_price = None
    try:
        standing_price = BillingService.get_active_negotiated_price(user_id, item_id)
    except Exception as e:  # noqa: BLE001 — a cache hiccup must not break a negotiation
        logger.warning(f"evaluate_offer standing price lookup failed, anchoring to listed: {e}")

    candidates = [listed_price]
    if standing_price is not None:
        try:
            standing = positive_myr(standing_price)
        except ValueError:
            return "Cannot evaluate - pricing could not be verified."
        # A floor raised since the quote invalidates that quote. In particular,
        # do not turn a stale quote into an automatic offer at the new floor.
        if standing >= min_price or messages is None:
            candidates.append(standing)

    # Clamp into [min_price, listed_price]
    anchor = min(max(min(candidates), min_price), listed_price)

    step = Decimal(str(COUNTER_STEP_RM))
    use_sen = listed_price <= 2 * step
    quote_format = ".2f" if use_sen or anchor % 1 else ".0f"

    def make_counter() -> Decimal | None:
        # SPEC-047: concede a rounded fraction of the gap on natural RM increments.
        gap = anchor - offer
        concession = _round_to_step(gap * Decimal(str(COUNTER_CONCESSION_RATIO)), SEN if use_sen else step)
        if use_sen:
            concession = max(concession, SEN)
        if concession <= 0:
            return None
        candidate = anchor - concession
        return candidate if offer < candidate < anchor else None

    counter = None
    accepted = False

    if offer >= listed_price:
        accepted = True
        result = f"ACCEPT: Offer of RM{offered_price} meets or exceeds listed price of RM{float(listed_price)}."
        if messages is not None:
            result = f"ACCEPT: Offer accepted at RM{anchor:.2f}. Ask the buyer to confirm this amount."
    elif offer > min_price:
        # SPEC-086 final business rule 1: an offer strictly above the
        # seller's private minimum is accepted immediately at the offered
        # price — no further counteroffer, regardless of the anchor.
        accepted = True
        if messages is not None:
            result = f"ACCEPT: Offer of RM{offer:.2f} is authorized. Ask the buyer to confirm this amount."
        else:
            result = (
                f"ACCEPT: Offer of RM{offered_price} matches or beats your current price of "
                f"RM{anchor:.2f}. Take the deal."
            )
    elif offer == min_price:
        # SPEC-086 final business rule 2: an offer exactly at the private
        # minimum enters a three-round bargaining window. The first three
        # genuine rounds seek a higher price; the next valid exact-minimum
        # offer after three completed rounds is accepted if the buyer
        # maintains the price. Duplicate deliveries are deduplicated by
        # update_id upstream and the round counter is incremented once per
        # accepted-for-counting round, so replays cannot inflate it.
        rounds = 0
        try:
            rounds = int(cache.redis_client.get(f"negotiation_rounds:{user_id}:{item_id}") or 0)
        except Exception:
            rounds = 0
        # Every in-range engagement counts as a completed bargaining round
        # (the seller countered, held or acknowledged this offer).
        rounds += 1
        if rounds <= MAX_BARGAIN_ROUNDS_AT_FLOOR:
            accepted = False
            counter = make_counter()
            if counter is None or counter <= min_price:
                # No meaningful concession left: invite a higher price for
                # this round without disclosing the floor.
                result = (
                    f"HOLD: RM{offer:.2f} is below what the item is worth. "
                    "If this is truly your best price, say so again and I'll "
                    "consider it seriously."
                )
                if messages is not None and rounds >= MAX_BARGAIN_ROUNDS_AT_FLOOR:
                    result = (
                        f"HOLD: RM{offer:.2f} is close to what I can accept. "
                        "Say this is your final offer one more time and we may have a deal."
                    )
            else:
                result = (
                    f"COUNTER: Offer of RM{offered_price} is below your price of "
                    f"RM{anchor:{quote_format}}. Counter with RM{counter:{quote_format}} "
                    f"(must stay ≤ RM{anchor:{quote_format}} — never go back up)."
                )
        else:
            # Three completed bargaining rounds: accept the maintained
            # exact-minimum offer (rule 2).
            accepted = True
            if messages is not None:
                result = f"ACCEPT: Offer of RM{offer:.2f} is authorized. Ask the buyer to confirm this amount."
            else:
                result = f"ACCEPT: Offer of RM{offer:.2f} matches your current price. Take the deal."
        cache.redis_client.setex(
            f"negotiation_rounds:{user_id}:{item_id}",
            3 * 86400,
            str(rounds),
        )
    elif offer >= min_price and (offer >= anchor or offer >= adjusted_threshold or (use_sen and anchor - offer <= SEN)):
        accepted = True
        result = (
            f"ACCEPT: Offer of RM{offered_price} matches or beats your current price of RM{anchor:.2f}. Take the deal."
        )
        if offer == min_price or use_sen or messages is not None:
            result = f"ACCEPT: Offer of RM{min(offer, anchor):.2f} is authorized. Ask the buyer to confirm this amount."
    elif offer >= min_price:
        # Legacy concession path — only reachable for offers above the floor
        # that somehow bypassed rules 1 and 2 (defensive; rules 1 and 2 cover
        # all offers > min and == min).
        counter = make_counter()
        if counter is None and anchor < listed_price and is_firm_offer(buyer_text):
            accepted = True
            result = f"ACCEPT: Offer of RM{offer:.2f} is authorized. Ask the buyer to confirm this amount."
        elif counter is None:
            result = (
                f"HOLD: Offer of RM{offered_price} is close to your price of RM{anchor:{quote_format}}. "
                f"Restate RM{anchor:{quote_format}} and don't go lower this round."
            )
            if messages is not None and anchor < listed_price:
                result += " Invite the buyer to state their final offer."
        else:
            result = (
                f"COUNTER: Offer of RM{offered_price} is below your price of RM{anchor:{quote_format}}. "
                f"Counter with RM{counter:{quote_format}} (must stay ≤ RM{anchor:{quote_format}} — never go back up)."
            )
    else:
        # Below the floor — hold without disclosing min_price (SPEC-044/047/084).
        counter = None
        if anchor > min_price:
            result = (
                f"REJECT_FLOOR: Offer of RM{offered_price} is too low to accept. "
                f"Your standing price is still RM{anchor:{quote_format}}. Restate that number and invite them "
                f"to come up. Concede nothing this round. "
                f"Do NOT say this is your lowest, that you cannot go lower, or name any minimum "
                f"or floor — none of that is true and none of it is yours to say."
            )
        else:
            result = (
                f"REJECT_FLOOR: Offer of RM{offered_price} is too low to accept. "
                "Restate the price you last quoted, invite them to come up, and concede nothing this round. "
                "Do NOT say this is your lowest, that you cannot go lower, or name any minimum "
                "or floor — none of that is true and none of it is yours to say."
            )
    if user_id and item_id:
        try:
            active_price = None
            if accepted and offer < listed_price:
                active_price = min(offer, anchor)
            elif counter is not None:
                active_price = counter
            if active_price is not None:
                cache.redis_client.setex(
                    f"negotiated_price:{user_id}:{item_id}",
                    3 * 86400,
                    f"{active_price:.2f}" if use_sen else str(float(active_price)),
                )
                # SPEC-041: signal SSE stream to emit a data-discount frame.
                context.pending_discount.set(float(active_price))
        except Exception as e:
            logger.warning(f"evaluate_offer failed to cache negotiated price: {e}")
            if active_price is not None:
                return "ERROR: The quote could not be saved. Ask the buyer to retry before confirming a price."

    logger.info(f"evaluate_offer result={result.split(':', 1)[0]} item_id={item_id}")
    return result
