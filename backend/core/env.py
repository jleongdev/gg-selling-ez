import os
from pathlib import Path

from dotenv import load_dotenv

# The backend's OWN .env — `backend/.env`, resolved from this file's package
# rather than its directory. This module used to live at `backend/env.py` and
# computed the path with `dirname(__file__)`; SPEC-092 moved it into `core/`
# without adjusting that, so it spent its life loading `backend/core/.env`,
# which has never existed (SPEC-097). Production never noticed — Infisical
# injects the variables directly — but local development without Infisical is
# the entire reason a `.env` exists.
#
# Still deliberately NOT `find_dotenv`: the tree is not walked, so the backend
# can never pick up a stray repo-root or frontend env file.
ENV_FILE = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(ENV_FILE)

SUPABASE_URL = os.getenv("SUPABASE_URL")
ADMIN_SUPABASE_KEY = os.getenv("ADMIN_SUPABASE_KEY")
USER_SUPABASE_KEY = os.getenv("USER_SUPABASE_KEY")
DATABASE_URL = os.getenv("DATABASE_URL")

REDIS_URL = os.getenv("REDIS_URL")
if not REDIS_URL:
    redis_host = os.getenv("REDIS_HOST")
    redis_port = os.getenv("REDIS_PORT")
    redis_password = os.getenv("REDIS_PASSWORD")
    redis_username = os.getenv("REDIS_USERNAME", "default")
    redis_ssl = os.getenv("REDIS_SSL", "true").lower() == "true"

    if redis_host and redis_port and redis_password:
        protocol = "rediss" if redis_ssl else "redis"
        REDIS_URL = f"{protocol}://{redis_username}:{redis_password}@{redis_host}:{redis_port}"
    elif not os.getenv("VERCEL"):
        REDIS_URL = "redis://localhost:6379"

# Upper bound on the shared Redis connection pool, per worker process. Left
# unbounded, a burst of concurrent requests can open connections without limit;
# the ceiling here is sized for the 32-thread default executor `main.py`
# installs (`ASYNCIO_EXECUTOR_THREADS`) plus headroom.
REDIS_MAX_CONNECTIONS = int(os.getenv("REDIS_MAX_CONNECTIONS", "50"))

# Every request makes synchronous Redis round trips (rate limit, session, ban
# check). Without a socket timeout a network stall parks the calling thread
# forever, and with it, eventually, the whole worker (audit REL-1).
REDIS_SOCKET_TIMEOUT = float(os.getenv("REDIS_SOCKET_TIMEOUT", "2"))

# The loop's default executor is what `asyncio.to_thread` runs on. Python sizes
# it at min(32, cpu_count + 4) — five or six threads on a Lightsail box — which
# one slow dependency can exhaust. Sized explicitly in the lifespan.
ASYNCIO_EXECUTOR_THREADS = int(os.getenv("ASYNCIO_EXECUTOR_THREADS", "32"))

IS_PROD = (os.getenv("ENV") or "development").lower() in ("production", "prod")

ILMU_API_KEY = os.getenv("ILMU_API_KEY")
ILMU_BASE_URL = os.getenv("ILMU_BASE_URL", "https://api.ilmu.ai/v1").rstrip("/")
ILMU_MODEL = os.getenv("ILMU_MODEL", "ilmu-v3.1")
ILMU_VISION_MODEL = os.getenv("ILMU_VISION_MODEL", "ilmu-vision-v1.3")
STRIPE_API_KEY = os.getenv("STRIPE_API_KEY")
STRIPE_WEBHOOK_SECRET = os.getenv("STRIPE_WEBHOOK_SECRET")

# Telegram seller bot (SPEC-081). Provisioned from Infisical /Backend.
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_WEBHOOK_SECRET = os.getenv("TELEGRAM_WEBHOOK_SECRET")

RESEND_API_KEY = os.getenv("RESEND_API_KEY")
RESEND_WEBHOOK_SECRET = os.getenv("RESEND_WEBHOOK_SECRET")
# Inbound mail (e.g. support@gg-selling-ez.app) has no real mailbox yet — forward it
# to a real inbox instead of standing up a full mail server.
RESEND_FORWARD_TO = os.getenv("RESEND_FORWARD_TO")


def _default_sender(frontend_url: str | None) -> str | None:
    """`noreply@<storefront domain>` for a public storefront, else None.

    Prod never set RESEND_FORWARD_FROM, and the mailer refuses to send without
    a sender, so every receipt, alert and reset email silently failed
    (SPEC-090). The storefront's own domain is the verified Resend sender.
    """
    from urllib.parse import urlparse

    host = (urlparse(frontend_url or "").hostname or "").lower()
    if not host or "." not in host or host.endswith(".localhost") or host.replace(".", "").isdigit():
        return None
    if host.startswith("www."):
        host = host[4:]
    return f"gg-selling-ez <noreply@{host}>"


RESEND_FORWARD_FROM = os.getenv("RESEND_FORWARD_FROM") or _default_sender(os.getenv("FRONTEND_URL"))
# Only these recipient addresses get forwarded. Inbound receiving is domain-wide
# (any address @gg-selling-ez.app hits the webhook), so this allowlist keeps bounces/
# auto-replies to RESEND_FORWARD_FROM (and anything else unexpected) from being
# forwarded — which would otherwise risk a mail loop.
RESEND_ALLOWED_RECIPIENTS = {
    addr.strip().lower() for addr in os.getenv("RESEND_ALLOWED_RECIPIENTS", "").split(",") if addr.strip()
}

# SPEC-074: local dev email sink. When SMTP_HOST is set, every outbound email
# goes to that SMTP server (Mailpit in dev) instead of the Resend API —
# catch-all, instant, and nothing ever leaves the machine. Production never
# sets it, so the Resend path there is untouched. SMTP_PORT tolerates an
# empty-string override (present-but-falsy, the conftest pattern).
SMTP_HOST = os.getenv("SMTP_HOST")
SMTP_PORT = int(os.getenv("SMTP_PORT") or 1025)
SMTP_FROM = os.getenv("SMTP_FROM")

# SPEC-074 Phase 2: the admin inbox for operational alerts (sale alerts,
# human-handoff pings, sandbox-free receipt alerts). This used to be overloaded
# onto RESEND_FORWARD_TO — the inbound-mail forwarding target — which conflated
# two concerns. ADMIN_NOTIFY_EMAIL is the honest name; the Resend var remains
# the fallback so existing deployments keep working without a new secret.
ADMIN_NOTIFY_EMAIL = os.getenv("ADMIN_NOTIFY_EMAIL") or RESEND_FORWARD_TO

# Public URL of the storefront frontend, used for Stripe redirect URLs etc.
FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:3000").rstrip("/")

# Public URL of the dedicated Admin Console Vercel project.
ADMIN_URL = os.getenv("ADMIN_URL", "http://localhost:3001").rstrip("/")

# Public origin of this API, used to build the OAuth callback and the links in
# Supabase auth emails. Mirrors FRONTEND_URL's derivation rather than hardcoding
# a host, so a fork or a staging domain needs one variable, not two.
API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000").rstrip("/")

ADMIN_PREFIX = "/admin"

_is_https = FRONTEND_URL.startswith("https://")


# Public suffixes where sibling hosts belong to strangers; browsers refuse them.
_SHARED_HOSTING_SUFFIXES = {
    "vercel.app",
    "netlify.app",
    "herokuapp.com",
    "pages.dev",
    "workers.dev",
    "onrender.com",
    "fly.dev",
}


def _shared_cookie_domain(frontend_url: str, api_url: str) -> str | None:
    """The parent domain the storefront and the API share, as a cookie Domain.

    The API sets the readable CSRF cookie, and storefront JS must read it to
    echo it in `X-CSRF-Token`. On https://www.example.app and
    https://api.example.app a host-only cookie stays on the API host, so every
    mutation fails CSRF. Returns ".example.app" there. Returns None for
    localhost, IP hosts, and hosts with no shared parent: a host-only cookie
    already works when both run on one host.
    """
    from urllib.parse import urlparse

    a = (urlparse(frontend_url).hostname or "").lower()
    b = (urlparse(api_url).hostname or "").lower()
    if not a or not b or a == b or "." not in a or a.replace(".", "").isdigit():
        return None
    a_labels, b_labels = a.split("."), b.split(".")
    common: list[str] = []
    for x, y in zip(reversed(a_labels), reversed(b_labels), strict=False):
        if x != y:
            break
        common.insert(0, x)
    # A registrable domain has at least two labels; never set a public suffix.
    if len(common) < 2 or ".".join(common) in _SHARED_HOSTING_SUFFIXES:
        return None
    return "." + ".".join(common)


_default_cookie_domain = _shared_cookie_domain(FRONTEND_URL, API_BASE_URL)
LEGACY_SESSION_COOKIE_DOMAIN = None

# Admin session / 2FA configuration.
ADMIN_COOKIE_NAME = os.getenv("ADMIN_COOKIE_NAME", "admin_sid")
ADMIN_COOKIE_SECURE = os.getenv("ADMIN_COOKIE_SECURE", "true" if _is_https else "false").lower() == "true" and _is_https
ADMIN_COOKIE_SAMESITE = os.getenv("ADMIN_COOKIE_SAMESITE", "lax").lower()
ADMIN_COOKIE_PATH = os.getenv("ADMIN_COOKIE_PATH", "/")
ADMIN_COOKIE_DOMAIN = os.getenv("ADMIN_COOKIE_DOMAIN") or None
ADMIN_SESSION_TTL = int(os.getenv("ADMIN_SESSION_TTL", "7200"))  # sliding session, seconds
ADMIN_PREAUTH_TTL = int(os.getenv("ADMIN_PREAUTH_TTL", "300"))  # 2FA pre-auth handle, seconds

# Buyer session (SPEC-093). The same opaque-sid-in-Redis model as the admin
# cookie above, under its own names so an admin who is also a buyer holds both
# sessions in one browser without either clobbering the other.
#
# SameSite=lax, not strict, and deliberately: the Stripe return to
# /checkout/success and every Supabase email link are top-level cross-site GET
# navigations. Strict withholds the cookie on exactly those, which arrives at
# the app as a logout the moment someone pays or confirms an address.
USER_COOKIE_NAME = os.getenv("USER_COOKIE_NAME", "nl_sid")
USER_COOKIE_SECURE = os.getenv("USER_COOKIE_SECURE", "true" if _is_https else "false").lower() == "true" and _is_https
USER_COOKIE_SAMESITE = os.getenv("USER_COOKIE_SAMESITE", "lax").lower()
USER_COOKIE_PATH = os.getenv("USER_COOKIE_PATH", "/")
USER_COOKIE_DOMAIN = os.getenv("USER_COOKIE_DOMAIN") or None
# 30 days, sliding. Long on purpose: prod's managed Redis (Upstash) runs
# `noeviction` and rejects writes at the cap instead of dropping keys, so a long
# TTL costs nothing in eviction — what it buys is not asking people to sign in
# again every week. See ADR-0028.
USER_SESSION_TTL = int(os.getenv("USER_SESSION_TTL", str(30 * 24 * 3600)))
# The buyer's readable CSRF cookie, and the short-lived PKCE holder that carries
# the OAuth code verifier across the Google -> Supabase -> API redirect chain.
USER_CSRF_COOKIE_NAME = os.getenv("USER_CSRF_COOKIE_NAME", "nl_csrf")
USER_PKCE_COOKIE_NAME = os.getenv("USER_PKCE_COOKIE_NAME", "nl_pkce")
USER_PKCE_TTL = int(os.getenv("USER_PKCE_TTL", "600"))
# Sign-up confirmation: the PKCE verifier and email of a registration made in
# this browser, so the emailed link can sign in only the browser that asked.
# Lives as long as Supabase's confirmation link (24 hours by default).
USER_SIGNUP_COOKIE_NAME = os.getenv("USER_SIGNUP_COOKIE_NAME", "nl_signup")
USER_SIGNUP_TTL = int(os.getenv("USER_SIGNUP_TTL", "86400"))

# CSRF double-submit cookie configuration (admin console only).
CSRF_COOKIE_NAME = os.getenv("CSRF_COOKIE_NAME", "csrf_token")
CSRF_COOKIE_SECURE = os.getenv("CSRF_COOKIE_SECURE", "true" if _is_https else "false").lower() == "true" and _is_https
CSRF_COOKIE_SAMESITE = os.getenv("CSRF_COOKIE_SAMESITE", "lax").lower()
CSRF_COOKIE_DOMAIN = os.getenv("CSRF_COOKIE_DOMAIN") or _default_cookie_domain

# The Supabase Storage bucket user media lived in before SPEC-108. Read-only
# now: `core.media` maps its public URLs, still in older rows, onto R2 keys.
STORAGE_BUCKET = os.getenv("STORAGE_BUCKET", "images")

# User media (SPEC-108, ADR-0033): an R2 bucket served from our own domain.
# The credentials are an R2 API token scoped to that one bucket.
MEDIA_CDN_URL = os.getenv("MEDIA_CDN_URL", "").rstrip("/")
R2_ACCOUNT_ID = os.getenv("R2_ACCOUNT_ID", "")
R2_ACCESS_KEY_ID = os.getenv("R2_ACCESS_KEY_ID", "")
R2_SECRET_ACCESS_KEY = os.getenv("R2_SECRET_ACCESS_KEY", "")
R2_BUCKET = os.getenv("R2_BUCKET", "gg-selling-ez-media")
