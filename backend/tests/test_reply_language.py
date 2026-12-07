from domains.negotiation.language import conversation_language, detect_language


def test_detects_malay_mandarin_and_english():
    assert detect_language("1900 boleh/") == "ms"
    assert detect_language("可以便宜一点吗") == "zh"
    assert detect_language("can you do 1900?") == "en"
    assert detect_language("1900") is None


def test_no_signal_keeps_the_buyers_last_language():
    history = [{"role": "human", "content": "harga terbaik berapa?"}, {"role": "ai", "content": "RM2000"}]
    assert conversation_language("1900", history, "en") == "ms"


def test_falls_back_to_profile_language():
    assert conversation_language("1900", [], "zh") == "zh"


# --- SPEC-091: the language stays steady ------------------------------------

EN_CHAT = [
    {"role": "human", "content": "Hi, is this still available?"},
    {"role": "ai", "content": "Yes it is!"},
    {"role": "human", "content": "Can you do RM80 for it?"},
    {"role": "ai", "content": "Can do RM85."},
]
MS_CHAT = [
    {"role": "human", "content": "Boleh kurang sikit tak harga ni?"},
    {"role": "ai", "content": "Boleh, RM85."},
]


def _h(rows):
    return [dict(r) for r in rows]


import pytest  # noqa: E402


@pytest.mark.parametrize(
    "message",
    [
        "ok",
        "boleh",
        "85",
        "can lah",
        "Lim Excelyynx",
        "Regina Residence Usj 1, Regina, Jalan Subang Permai",
        "No 12 Taman Baru, 47500 Subang Jaya",
        "Yup confirm",
        "terima kasih",
    ],
)
def test_a_short_name_or_address_message_does_not_switch_an_english_chat(message):
    assert conversation_language(message, _h(EN_CHAT), "en") == "en"


@pytest.mark.parametrize("message", ["ok", "85", "thanks", "Lim Excelyynx", "yes"])
def test_a_short_message_does_not_switch_a_malay_chat(message):
    assert conversation_language(message, _h(MS_CHAT), "en") == "ms"


def test_a_clear_switch_still_switches():
    assert conversation_language("boleh kurang sikit lagi tak?", _h(EN_CHAT), "en") == "ms"
    assert conversation_language("可以便宜一点吗", _h(EN_CHAT), "en") == "zh"
    assert conversation_language("can you do it for that price please", _h(MS_CHAT), "en") == "en"


def test_one_stray_chinese_character_is_not_a_switch():
    assert conversation_language("ok 好", _h(EN_CHAT), "en") == "en"


def test_address_messages_do_not_vote():
    history = _h(EN_CHAT) + [{"role": "human", "content": "Jalan Baru, Taman Ada, 47500"}]
    assert conversation_language("ok", history, "en") == "en"


def test_every_language_gets_a_steady_directive():
    from domains.negotiation.bot import LANGUAGE_DIRECTIVES

    for code in ("en", "ms", "zh"):
        assert "Do not switch" in LANGUAGE_DIRECTIVES[code]
