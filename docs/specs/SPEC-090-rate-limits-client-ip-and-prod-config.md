---
id: SPEC-090
title: Unforgeable Client IP, Rate Limit Buckets, SSE Lifetime, and Default Mail Sender
status: complete
tags: [backend, security]
---

# Context and Objectives

A prod security and configuration audit found these problems:

- `get_client_ip` trusted `CF-Connecting-IP` from any caller. The raw `*.vercel.app` aliases skip Cloudflare, so a caller could rotate the header and avoid every per-IP limit.
- `/auth/session` runs on every page load but shared the login bucket.
- Checkout had no per-user limit, and each call opens a Stripe session.
- The notification SSE ran until Vercel killed it at 300 s, which logged about 12 timeout errors an hour.
- `RESEND_FORWARD_FROM` was unset on prod, so the mailer refused every email.

# Acceptance Criteria

- On Vercel, the peer is `x-real-ip`. Vercel overwrites it on every request.
- `CF-Connecting-IP` counts only when the peer is a Cloudflare IP. `X-Forwarded-For` never counts.
- Per-IP ceilings stay sized for 250 people on one IP (SPEC-043 load test). Per-user limits handle fairness.
- New buckets:
  - `session`: `/auth/session`, `/auth/callback`, `/auth/oauth`.
  - `chat`: non-stream `/chat/*`.
  - `webhook`: `/webhooks/*`, `/payment/webhook/*`.
- Checkout allows 10 calls per 10 minutes per user. The 11th call returns 429 with `Retry-After`.
- The SSE stream closes itself at 270 s and sends `retry: 1000`.
- An unset `RESEND_FORWARD_FROM` defaults to `gg-selling-ez <noreply@<storefront domain>>`.

# Technical Design and Contracts

- `core/ip.py`: Cloudflare ranges from cloudflare.com/ips, `is_cloudflare_ip`, `get_client_ip`.
- `core/limiter.py`: env-tunable ceilings and `resolve_route_limit`.
- `domains/billing/routes.py`: `CHECKOUT_USER_MAX, CHECKOUT_USER_WINDOW = 10, 600`.
- `core/notifications.py`: `SSE_MAX_SECONDS = 270`, `SSE_RETRY_MS = 1000`.
- `core/env.py`: `_default_sender(FRONTEND_URL)`.

# Implementation Files

- `backend/core/ip.py`, `limiter.py`, `notifications.py`, `env.py`
- `backend/domains/billing/routes.py`
- `backend/tests/test_ip.py`, `test_client_ip_trust.py`, `test_ip_rate_limit_middleware.py`, `test_rate_limit_buckets.py`, `test_routes_payment.py`, `test_routes_chat_notifications.py`, `test_sse_stream_auth.py`, `test_cookie_domain.py`
