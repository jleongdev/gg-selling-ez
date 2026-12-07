import logging
import re
import sys

from pythonjsonlogger import jsonlogger

# SPEC-091: the HTTP client logs every request URL at INFO, and the Telegram
# Bot API puts the bot token in the URL path (`/bot<id>:<secret>/sendMessage`).
# Those lines reached the Vercel logs. Redact at the record factory so every
# logger is covered, including vendored clients we do not configure.
_TELEGRAM_TOKEN = re.compile(r"/bot\d+:[A-Za-z0-9_-]{20,}")
_REDACTED = "/bot<redacted>"
_base_record_factory = logging.getLogRecordFactory()


def redact_secrets(text: str) -> str:
    return _TELEGRAM_TOKEN.sub(_REDACTED, text)


def _redacting_record_factory(*args, **kwargs):
    record = _base_record_factory(*args, **kwargs)
    if isinstance(record.msg, str) and "/bot" in record.msg:
        record.msg = redact_secrets(record.msg)
    if record.args:
        if isinstance(record.args, tuple):
            record.args = tuple(redact_secrets(a) if isinstance(a, str) else _redact_obj(a) for a in record.args)
        elif isinstance(record.args, dict):
            record.args = {k: redact_secrets(v) if isinstance(v, str) else v for k, v in record.args.items()}
    return record


def _redact_obj(value):
    # httpx passes the URL object itself as a %-format argument.
    text = str(value)
    return redact_secrets(text) if "/bot" in text else value


if getattr(logging.getLogRecordFactory(), "__name__", "") != "_redacting_record_factory":
    logging.setLogRecordFactory(_redacting_record_factory)


def setup_logger(name="nego_lah_backend"):
    logger = logging.getLogger(name)

    # Only configure if no handlers exist to prevent duplicate logs in case of reload
    if not logger.handlers:
        logger.setLevel(logging.INFO)

        logHandler = logging.StreamHandler(sys.stdout)

        # Format the log output as JSON
        # This includes standard logging fields like timestamp, level, name, and message
        formatter = jsonlogger.JsonFormatter("%(asctime)s %(levelname)s %(name)s %(message)s")

        logHandler.setFormatter(formatter)
        logger.addHandler(logHandler)

    return logger


# Global logger instance
logger = setup_logger()
