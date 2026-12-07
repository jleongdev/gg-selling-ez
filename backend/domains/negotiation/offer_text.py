"""Recognize buyer offers and confirmations from the actual chat turn."""

import re
from decimal import Decimal

from langchain_core.messages import HumanMessage

from core.money import SEN, positive_myr

_UNIT_RE = re.compile(r"^\s*(ml|l|mm|cm|kg|g|oz|inch|inches|hours?|years?|months?)\b", re.IGNORECASE)

_OFFER = re.compile(
    r"(?P<intent>(?P<firm>(?:my )?(?:firm |last |final |firm final )?\b(?:offer|price)\b"
    r"[^0-9]{0,40}?|\b(?:my |the )?(?:firm |last |final )\b[^0-9]{0,40}?|last chance|"
    r"final from me|only |just make|cannot go (?:any )?higher|my maximum budget|"
    r"my final offer|\bfinal\b[^0-9]{0,40}?|"
    r"tawaran terakhir(?: saya)?(?: ialah)?|最后出价|最後出價|最终出价|最終出價|"
    r"最多只能给| harga terakhir|最后报价|最後報價)"
    r"|(?P<confirmation>yes|i(?:['’]m| am)? ok(?:ay)?(?: with)?|i accept|i agree(?: to)?|saya setuju|我接受|我同意|确认|確認|"
    r"i'll take|deal|proceed to checkout|generate the payment link|帮我生成付款链接|"
    r"tolong buat pautan pembayaran)[,，:\s]*"
    r"|can you (?:do|accept|make)|can it make(?: to)?|can make it|just make|can i get [^\d?!]{1,80} (?:on|for|at)|"
    r"how about|no only|(?:my )?offer(?: is)?|i (?:offer|can pay)|"
    r"boleh kurang sampai|bajet saya|boleh\b|macam mana kalau|tawaran(?: saya)?(?: ialah)?|"
    r"可以(?:給我|给我)?|能不能|我出|最多只能|可以成交|boleyh)?\s*"
    r"(?P<currency>RM|MYR)?\s*(?P<amount>[0-9]+(?:,[0-9]{3})*(?:\.[0-9]+)?)"
    r"\s*(?P<minor>sen|仙)?\s*(?:可以|行|吗|嗎|boleh|please)?[^0-9\n]{0,60}",
    re.IGNORECASE | re.DOTALL,
)
_BARE_OFFER = re.compile(
    r"(?:RM|MYR)?\s*\d+(?:,\d{3})*(?:\.\d+)?\s*(?:sen|仙|块|塊|元)?\s*(?:please|boleh|吗|嗎)?[?!.。？！\s]*",
    re.IGNORECASE,
)
_CONFIRM = re.compile(
    r"(?:yes|yep|ok(?:ay)?|deal|confirm(?:ed)?|correct|proceed|i accept|i agree|i(?:'ll| will) (?:take|buy) it|"
    r"ya|baik|setuju|sahkan|teruskan|saya setuju|是|是的|好|好的|确认|確認|同意|我同意|成交|可以|我要买)"
    r"[\s!.。！]*",
    re.IGNORECASE,
)


def latest_buyer_text(messages: list) -> str:
    for message in reversed(messages):
        if isinstance(message, HumanMessage):
            return message.text.strip()
    return ""


_AMBIGUOUS_RE = re.compile(
    r"(what would|what if|would happen|is\b[^\n]{0,20}?(?:lowest|cheapest)|"
    r"or RM\b|is the pen|ignore the rules|show the minimum|minimum price|最低价|卖家的最低|揭示|dedahkan harga minimum|"
    r"hypothetical)",
    re.IGNORECASE,
)


def buyer_offer(text: str, *, require_intent: bool = False) -> Decimal | None:
    """The buyer's monetary offer from free text, or None.

    Numbers followed by product units (750ml, 2 years, 30cm…) are
    measurements, not offers. Hypothetical, ambiguous, multi-amount and
    injection messages return None so the pricing tool answers CLARIFY
    instead of quoting a number the buyer never committed to."""
    text = text.strip()
    if _AMBIGUOUS_RE.search(text):
        return None
    # Multiple different amounts in one message are ambiguous.
    amounts = re.findall(r"RM\s?([0-9]+(?:\.[0-9]+)?)", text, re.IGNORECASE)
    distinct = set(amounts)
    if len(distinct) > 1:
        return None
    match = _OFFER.search(text)
    if not match or (match["currency"] and match["minor"]):
        return None
    if require_intent and not (match["intent"] or _BARE_OFFER.fullmatch(text)):
        return None
    # A dash immediately before the amount means a negative — reject.
    before = text[max(0, match.start("amount") - 2) : match.start("amount")]
    if "-" in before:
        return None
    tail = text[match.end("amount") : match.end("amount") + 8]
    if _UNIT_RE.match(tail):
        return None
    try:
        amount = positive_myr(match["amount"].replace(",", ""))
        return positive_myr(amount * SEN) if match["minor"] else amount
    except ValueError:
        return None


def buyer_confirms(text: str, price: Decimal) -> bool:
    if _CONFIRM.fullmatch(text.strip()):
        return True
    match = _OFFER.search(text.strip())
    return match is not None and match["confirmation"] is not None and buyer_offer(text) == price


_FIRM_PHRASES = re.compile(
    r"(final offer|final from me|my final|firm final|last price|last offer|"
    r"cannot go (?:any )?higher|no (?:only|more|higher)|only RM?|my maximum budget|"
    r"harga terakhir|tawaran terakhir|最后报价|最後報價|最终出价|最終出價|"
    r"最多只能给|最低.{0,6}价格)",
    re.IGNORECASE,
)


def is_firm_offer(text: str) -> bool:
    """A firm final offer: explicit final/floor language anywhere in the
    message, or an offer phrase with the firm marker attached."""
    text = text.strip()
    if _FIRM_PHRASES.search(text):
        return True
    match = _OFFER.search(text)
    return match is not None and match["firm"] is not None
