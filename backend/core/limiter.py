import os

from core.cache import check_rate_limit, get_rate_limit_retry_after

# All rate limiting is the pre-routing `IPRateLimitMiddleware` (SPEC-077) plus
# per-user `check_rate_limit` calls. The slowapi `Limiter` that used to live
# here decorated no route after SPEC-077 and was removed (audit PRF-2).

# Per-IP ceilings (SPEC-090). Fixed one-minute windows in Redis, keyed on the
# client IP from core.ip (which a caller cannot forge).
#
# They are deliberately coarse. One IP can be a whole room: conference wifi,
# a campus, or a Malaysian mobile carrier's carrier-grade NAT. Load tests
# before the SPEC-043 conference demo sized them for 250 people on one address
# (see tests/test_rate_limit_sizing.py). They exist to stop one scripted
# machine flooding the API. Per-person fairness is the job of the per-user
# limits behind them, which an IP cannot share:
#   login 10/15 min per email+IP and 30/15 min per account; register and
#   forgot-password 5/15 min; chat 10/min per user; AI tokens 1M/30 min per
#   user; checkout 10/10 min per user; re-auth for email/password changes.
# Every value can be overridden with its env var, without a rebuild.
CATALOG_LIMIT = os.getenv("CATALOG_RATE_LIMIT", "6000/minute")
SESSION_LIMIT = os.getenv("SESSION_RATE_LIMIT", "3000/minute")  # /auth/session runs on every page load
AUTH_LIMIT = os.getenv("AUTH_RATE_LIMIT", "120/minute")  # credential endpoints only
ADMIN_AUTH_LIMIT = os.getenv("ADMIN_AUTH_RATE_LIMIT", "60/minute")
CHAT_STREAM_LIMIT = os.getenv("CHAT_STREAM_RATE_LIMIT", "300/minute")  # LLM turns
CHAT_LIMIT = os.getenv("CHAT_RATE_LIMIT", "3000/minute")  # history, read receipts, typing pings
NOTIFICATION_STREAM_LIMIT = os.getenv("NOTIFICATION_STREAM_RATE_LIMIT", "2000/minute")
CHECKOUT_LIMIT = os.getenv("CHECKOUT_RATE_LIMIT", "600/minute")
ACCOUNT_LIMIT = os.getenv("ACCOUNT_RATE_LIMIT", "1000/minute")
WEBHOOK_LIMIT = os.getenv("WEBHOOK_RATE_LIMIT", "1200/minute")  # Stripe/Telegram/Resend share few source IPs
DEFAULT_LIMIT = os.getenv("DEFAULT_RATE_LIMIT", "3000/minute")

_SESSION_PATHS = ("/auth/session", "/auth/callback", "/auth/oauth")
_WEBHOOK_PATHS = ("/webhooks/", "/payment/webhook/")


def parse_rate_limit(limit_str: str) -> tuple[int, int]:
    """Parse string format like '6000/minute' or '10/second' into (max_requests, window_seconds)."""
    count_str, _, unit = limit_str.partition("/")
    count = int(count_str.strip())
    unit = unit.strip().lower()
    if unit in ("s", "sec", "second"):
        window = 1
    elif unit in ("m", "min", "minute"):
        window = 60
    elif unit in ("h", "hr", "hour"):
        window = 3600
    elif unit in ("d", "day"):
        window = 86400
    else:
        window = 60
    return count, window


def resolve_route_limit(path: str) -> tuple[str, str]:
    """Map request path to bucket name and rate limit string."""
    if path.startswith(_WEBHOOK_PATHS):
        return "webhook", WEBHOOK_LIMIT
    if path.startswith("/admin/auth"):
        return "admin_auth", ADMIN_AUTH_LIMIT
    if path.startswith(_SESSION_PATHS):
        return "session", SESSION_LIMIT
    if path.startswith("/auth"):
        return "auth", AUTH_LIMIT
    if path.startswith("/chat/stream"):
        return "chat_stream", CHAT_STREAM_LIMIT
    if path.startswith("/chat/notifications"):
        return "notifications", NOTIFICATION_STREAM_LIMIT
    if path.startswith("/chat"):
        return "chat", CHAT_LIMIT
    if path.startswith("/payment/checkout"):
        return "checkout", CHECKOUT_LIMIT
    if path.startswith("/user"):
        return "user", ACCOUNT_LIMIT
    if path.startswith("/items"):
        return "items", CATALOG_LIMIT
    return "default", DEFAULT_LIMIT


def check_ip_rate_limit(path: str, ip: str) -> tuple[bool, int]:
    """
    Check if IP has exceeded the limit for a path.
    Returns (is_allowed, retry_after_seconds).
    """
    bucket, limit_str = resolve_route_limit(path)
    max_requests, window = parse_rate_limit(limit_str)
    key = f"ip:{bucket}:{ip}"
    allowed = check_rate_limit(key, max_requests=max_requests, window=window)
    if not allowed:
        retry_after = get_rate_limit_retry_after(key, default=window)
        return False, retry_after
    return True, 0
