"""SPEC-091: the Telegram bot token must never reach the logs."""

import logging

import core.logger  # noqa: F401 — installs the redacting record factory

TOKEN_URL = "https://api.telegram.org/bot123456:FAKE-token-for-tests-only_xxxxxxxx/sendMessage"


def test_token_in_a_formatted_argument_is_redacted(caplog):
    class FakeURL:
        def __str__(self):
            return TOKEN_URL

    with caplog.at_level(logging.INFO, logger="httpx"):
        logging.getLogger("httpx").info('HTTP Request: %s %s "%s"', "POST", FakeURL(), "HTTP/1.1 200 OK")

    text = caplog.text
    assert "FAKE-token" not in text
    assert "/bot<redacted>/sendMessage" in text


def test_token_in_the_message_itself_is_redacted(caplog):
    with caplog.at_level(logging.INFO):
        logging.getLogger("anything").info(f"calling {TOKEN_URL}")
    assert "FAKE-token" not in caplog.text


def test_ordinary_messages_are_untouched(caplog):
    with caplog.at_level(logging.INFO):
        logging.getLogger("anything").info("robot /bottom of page %s", "ok")
    assert "robot /bottom of page ok" in caplog.text
