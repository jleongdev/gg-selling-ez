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
