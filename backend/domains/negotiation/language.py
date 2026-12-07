"""Reply in the language the buyer is writing in, not their profile default.

The storefront sends no language, so the profile default ("en") was forced on
every turn and a buyer writing Malay or Mandarin got English back.
"""

import re

_CJK = re.compile(r"[㐀-鿿豈-﫿]")
_WORD = re.compile(r"[a-z]+")
_MALAY = {
    "boleh",
    "tak",
    "tidak",
    "saya",
    "awak",
    "harga",
    "nak",
    "ke",
    "tu",
    "ni",
    "kurang",
    "lagi",
    "berapa",
    "murah",
    "mahal",
    "terima",
    "kasih",
    "bagi",
    "dengan",
    "untuk",
    "ada",
    "sikit",
    "jual",
    "beli",
    "barang",
    "ini",
    "itu",
    "mau",
    "mahu",
    "dah",
    "sudah",
    "belum",
    "kenapa",
    "macam",
    "mana",
    "apa",
    "bila",
    "hantar",
    "bayar",
    "baik",
    "betul",
    "kita",
    "korang",
    "je",
    "jer",
    "pun",
    "atau",
    "dan",
    "yang",
    "lah",
    "kot",
    "ringgit",
    "baru",
    "lama",
    "guna",
    "cantik",
}
_ENGLISH = {
    "the",
    "is",
    "are",
    "can",
    "how",
    "what",
    "price",
    "do",
    "you",
    "i",
    "it",
    "and",
    "please",
    "this",
    "that",
    "would",
    "will",
    "much",
    "offer",
    "deal",
    "buy",
    "want",
    "still",
    "available",
    "condition",
    "does",
    "have",
    "with",
    "for",
    "my",
    "your",
    "good",
    "yes",
    "no",
    "okay",
    "thanks",
}


def _counts(text: str) -> tuple[int, int, int, int]:
    """(chinese chars, malay words, english words, all words) in text."""
    words = _WORD.findall(text.lower())
    return (
        len(_CJK.findall(text)),
        sum(w in _MALAY for w in words),
        sum(w in _ENGLISH for w in words),
        len(words),
    )


def detect_language(text: str | None) -> str | None:
    """'zh', 'ms' or 'en' when the text leans that way; None when it carries no signal."""
    if not text:
        return None
    chinese, malay, english, _ = _counts(text)
    if chinese:
        return "zh"
    if malay > english:
        return "ms"
    if english > malay:
        return "en"
    return None


# A Malaysian name or address carries Malay words ("Taman Baru", "Jalan
# Ampang") whatever language the buyer is chatting in. Such a message is not
# evidence of a language switch.
_DETAILS = re.compile(r"\d{4,}|\d.*,|,.*\d|\b(jalan|jln|taman|tmn|lorong|persiaran|no\.?)\b", re.IGNORECASE)
_VOTE_WINDOW = 6


def strong_language(text: str | None) -> str | None:
    """A language only when the message clearly switches to it (SPEC-091).

    One stray word ("ok", "boleh", "lah"), a number, a name or an address is
    not a switch. Chinese needs two characters. Malay or English needs a
    message of three or more words, with at least two more words of that
    language than of the other.
    """
    if not text or _DETAILS.search(text):
        return None
    chinese, malay, english, words = _counts(text)
    if chinese >= 2:
        return "zh"
    # Set phrases ("terima kasih", "thank you") are said in any language.
    if words < 3:
        return None
    if malay >= 2 and malay - english >= 2:
        return "ms"
    if english >= 2 and english - malay >= 2:
        return "en"
    return None


def _established(history: list[dict]) -> str | None:
    """The language most of the buyer's recent messages lean to; ties go to the newest."""
    votes: list[str] = []
    for row in reversed(history or []):
        if row.get("role") != "human":
            continue
        text = row.get("content") or ""
        if _DETAILS.search(text):
            continue
        found = detect_language(text)
        if found:
            votes.append(found)
        if len(votes) >= _VOTE_WINDOW:
            break
    if not votes:
        return None
    best = max(votes.count(lang) for lang in set(votes))
    return next(lang for lang in votes if votes.count(lang) == best)


def conversation_language(message: str, history: list[dict], fallback: str | None) -> str:
    """The language to reply in, kept steady across the conversation (SPEC-091).

    A clear switch in the latest message wins. Otherwise the buyer's recent
    messages decide, so one short or mixed message does not flip the reply.
    With no history, the latest message's lean, else the fallback.
    """
    switched = strong_language(message)
    if switched:
        return switched
    established = _established(history)
    if established:
        return established
    found = None if _DETAILS.search(message or "") else detect_language(message)
    return found or (fallback or "en").lower().strip()
