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


def detect_language(text: str | None) -> str | None:
    """'zh', 'ms' or 'en' when the text says so; None when it carries no signal."""
    if not text:
        return None
    if _CJK.search(text):
        return "zh"
    words = _WORD.findall(text.lower())
    malay = sum(w in _MALAY for w in words)
    english = sum(w in _ENGLISH for w in words)
    if malay > english:
        return "ms"
    if english > malay:
        return "en"
    return None


def conversation_language(message: str, history: list[dict], fallback: str | None) -> str:
    """The latest message's language, else the buyer's most recent clear one, else the fallback."""
    found = detect_language(message)
    if found:
        return found
    for row in reversed(history or []):
        if row.get("role") == "human":
            found = detect_language(row.get("content"))
            if found:
                return found
    return (fallback or "en").lower().strip()
