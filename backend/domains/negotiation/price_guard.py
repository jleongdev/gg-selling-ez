"""The agent may only state prices the server has authorised (SPEC-093).

`create_checkout_link` already refuses a price below the floor, but nothing
checked what the model *said*. Observed in production: with no tool call, it
offered RM25 on an RM89 item with a higher floor, then failed at checkout.

Two server-side steps, neither of which trusts the model:

1. `evaluate_buyer_offer` runs `evaluate_offer` when the buyer names a price.
2. `enforce_prices` replaces a reply that quotes an unauthorised price.
"""

import re

from core.logger import logger

from . import context

_AMOUNT = r"(\d[\d,]*(?:\.\d+)?)"
AMOUNT_RE = re.compile(rf"(?:\bRM\s*{_AMOUNT})|(?:{_AMOUNT}\s*(?:ringgit\b|令吉|块))", re.IGNORECASE)

# Words that may surround a number in a casual offer ("cmon bro 70 pls"). Any
# other word means the number may be something else, such as a postcode.
OFFER_WORDS = frozenset(
    "a about ah at bagi boleh boss bro can checkout cmon come deal do for give how i ill if is it just ke "
    "kah la lah last leh me my nak now offer ok okay on only pay please pls sis tak take then u what will "
    "would you".split()
)
NUMBER_RE = re.compile(r"\d+(?:\.\d+)?")

CLAUSE_SPLIT_RE = re.compile(r"\n|(?<=[.!?])\s+|[。！？，；]|[,;]\s|\s[-–—]\s|\bbut\b|\btapi\b|但", re.IGNORECASE)
REFUSAL_RE = re.compile(
    r"too low|(?:a bit|quite|very|still|way) low|(?:quite|very) close|getting closer|no deal"
    r"|won['’]?t work|doesn['’]?t work|not (?:quite )?enough|you (?:want|offered|mentioned)"
    r"|can(?:['’]?t|not| not) (?:accept|do|take|go that low|go (?:down )?to)"
    r"|terlalu rendah|rendah sangat|tak boleh|tidak boleh|太低|不行|不能接受",
    re.IGNORECASE,
)
# "I can't go below RM40" reads as a refusal but states a price.
FLOOR_CLAIM_RE = re.compile(r"below|lower than|lowest|under|kurang dari|paling rendah|最低|低于", re.IGNORECASE)

# Tools whose results carry real prices the agent may repeat.
PRICE_SOURCE_TOOLS = {"get_item_info", "search_items", "list_all_items", "check_user_orders"}

SAFE_REPLIES = {
    "en": "The price for this item is RM{price} right now. Send me your offer and I'll check it for you.",
    "ms": "Harga barang ini sekarang RM{price}. Hantar tawaran anda dan saya akan semak.",
    "zh": "这件商品目前的价格是 RM{price}。把您的出价发给我，我帮您确认。",
}


def amounts(text: str) -> list[float]:
    return [float((a or b).replace(",", "")) for a, b in AMOUNT_RE.findall(text or "")]


def casual_offer(message: str) -> float | None:
    """The price in a message made only of one number and offer words, or None."""
    text = (message or "").lower().replace("'", "").replace("’", "")
    numbers = {float(n) for n in NUMBER_RE.findall(text)}
    words = re.findall(r"[^\W\d_]+", NUMBER_RE.sub(" ", text))
    if len(numbers) != 1 or not set(words) <= OFFER_WORDS:
        return None
    return numbers.pop()


def _listed_and_authorised(user_id: str, item_id: str) -> tuple[float, float] | None:
    """(listed price, lowest price the agent may state), or None if unknown."""
    from domains.billing import BillingService
    from domains.catalog import CatalogService

    try:
        listed = float((CatalogService.get_item_card(item_id) or {}).get("price") or 0)
    except Exception as e:  # noqa: BLE001
        logger.warning(f"price guard could not read item_id={item_id}: {e}")
        return None
    if listed <= 0:
        return None
    try:
        standing = BillingService.get_active_negotiated_price(user_id, item_id)
    except Exception as e:  # noqa: BLE001 — fail closed to the listing
        logger.warning(f"price guard standing price lookup failed: {e}")
        standing = None
    return listed, min(listed, float(standing)) if standing is not None else listed


def evaluate_buyer_offer(user_id: str | None, item_id: str | None, message: str) -> str | None:
    """Run `evaluate_offer` for a price in the buyer's message; return a note for the model."""
    if not user_id or not item_id:
        return None
    named = amounts(message)
    casual = casual_offer(message)
    if casual is not None:
        named.append(casual)
    if not named:
        return None
    prices = _listed_and_authorised(user_id, item_id)
    if not prices:
        return None
    offers = [a for a in named if 0 < a < prices[0]]
    if not offers:
        return None

    from .tools.negotiation import evaluate_offer

    offer = min(offers)
    try:
        result = evaluate_offer.invoke({"item_id": item_id, "offered_price": offer})
    except Exception as e:  # noqa: BLE001 — the reply guard still applies
        logger.warning(f"server-side offer evaluation failed: {e}")
        return None
    context.server_evaluation.set((item_id, offer, result))
    return (
        f"SYSTEM: The server already ran evaluate_offer for RM{offer:g}. Result: {result}\n"
        "Follow it exactly. Never state a price that did not come from this result."
    )


def enforce_prices(text: str, user_id: str | None, item_id: str | None, trace_results, language: str = "en") -> str:
    """Replace a reply that states a price below what the server authorised.

    `trace_results` is an iterable of (tool name, result) pairs from this turn.
    A price inside a clause that only refuses it ("RM5 is too low") is allowed.
    """
    if not item_id or not amounts(text):
        return text
    prices = _listed_and_authorised(user_id, item_id)
    if not prices:
        return text
    authorised = prices[1]
    known = {a for name, result in trace_results if name in PRICE_SOURCE_TOOLS for a in amounts(result)}

    for clause in CLAUSE_SPLIT_RE.split(text):
        if REFUSAL_RE.search(clause) and not FLOOR_CLAIM_RE.search(clause):
            continue
        for amount in amounts(clause):
            if amount < authorised - 0.01 and amount not in known:
                logger.warning(f"Blocked an unauthorised price RM{amount:g} < RM{authorised:g} for item_id={item_id}")
                shown = f"{authorised:.0f}" if authorised.is_integer() else f"{authorised:.2f}"
                return SAFE_REPLIES.get(language, SAFE_REPLIES["en"]).format(price=shown)
    return text
