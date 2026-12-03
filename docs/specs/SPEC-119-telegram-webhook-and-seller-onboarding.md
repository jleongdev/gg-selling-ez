---
id: SPEC-119
title: Telegram Webhook and Seller Onboarding (Day 1)
status: complete
priority: high
tags: [backend, telegram, webhooks, redis, identity]
assigned: jackson
---

# Context and Objectives

Sellers list items through a Telegram bot. Day 1 delivers the inbound webhook,
secret verification, `/start` onboarding, and Redis conversation state.
`SellerService` (identity) and the `telegram_sellers` table already exist.
No new tables or migrations are needed by this spec (a separate authorized
migration granted service_role SELECT on `public.items`).

The backend deploys to Vercel serverless. The webhook must finish all
processing before it returns HTTP 200. Telegram retries non-200 responses, so
an untracked background task after the response may be killed mid-flow.

Out of scope: photo upload and AI drafts (Day 2), item CRUD and sale alerts
(Day 3).

# Acceptance Criteria

All criteria verified. Each marks how it was proven:
(L) = live-tested against real Telegram, Redis, and Supabase dev.
(A) = automated test coverage in `backend/tests/test_telegram_webhook.py`.

- [x] (L+A) The webhook rejects a request when `TELEGRAM_WEBHOOK_SECRET` is
      unset on the server, or when the `X-Telegram-Bot-Api-Secret-Token`
      header is missing or wrong. It returns 400 and does no processing.
- [x] (A) `POST /webhooks/telegram` returns 200 only after the update is
      fully processed. No untracked background tasks after the response.
- [x] (L+A) `/start` upserts the seller through
      `SellerService.upsert_telegram_seller`.
- [x] (L+A) A repeated `/start` is idempotent. It resumes incomplete
      onboarding at the saved step. It shows the main menu for a completed
      seller. Live-verified for a registered seller.
- [x] (A) Onboarding asks for an optional phone number, then an optional
      email. Each step offers a Skip button. Each prompt explains the purpose
      of the data: phone for buyer inquiries, email for fallback sale alerts.
- [x] (A) Skip or a valid value advances the state; an invalid value
      re-prompts.
- [x] (A) Conversation state is stored in Redis with a TTL and expires.
- [x] (L+A) The main menu shows Create Listing for sellers with 0 items.
- [x] (A) The main menu shows Create Listing, Check Status, Edit Listing, and
      Delete Listing for sellers with 1 or more items. Item count comes from
      the existing `CatalogService` interface. No direct Supabase queries.
- [x] (L) Day 2 and Day 3 menu buttons reply with a "coming soon" message
      (Create Listing placeholder live-tested; status/edit/delete covered by
      automated tests).
- [x] (A) A duplicate delivery of a completed update causes no side effects.
- [x] (A) A delivery skipped because another delivery is in flight causes no
      side effects.
- [x] (A) A failed update releases its claim. A retry of the same update id
      is processed again.
- [x] (A) After the state TTL expires, `/start` resumes onboarding for an
      incomplete seller and shows the main menu for a completed seller. This
      works for sellers who skipped both contact fields.
- [x] (L+A) `uv run pytest tests/test_domain_boundaries.py` and
      `uv run ruff check .` stayed green throughout.

# Technical Design and Contracts

- Route: `POST /webhooks/telegram` in `domains/webhooks/routes.py`.
  - Reject when `TELEGRAM_WEBHOOK_SECRET` is unset server-side. Reject when
    the header is missing or mismatched. Use a constant-time comparison.
  - Process the whole update, then return 200. All Telegram API calls and
    state writes complete before the response.
- Telegram API client: `domains/webhooks/telegram_client.py`. Async `httpx2`
  wrapper. `send_message(chat_id, text, reply_markup=None)`. Never log the
  bot token.
- Conversation state: `domains/webhooks/telegram_state.py`. Key
  `tg:state:{chat_id}` on `core.cache.redis_client`. `setex` with a 30 minute
  TTL. State holds the flow step and collected contact fields.
- Update deduplication: key `tg:seen:{update_id}` in Redis. The webhook
  claims an update with `set(nx=True, ex=600)` before processing. The claim
  value is `processing`. On success it becomes `done` with a 24 hour TTL,
  longer than Telegram's retry window. On failure the claim is deleted, so
  Telegram's retry is processed again. The webhook returns 200 for a claimed
  update. It returns 500 for a failed update so Telegram retries.
- Onboarding completion after state expiry: the seller row is the source of
  truth. `updated_at != created_at` marks a completed onboarding. The bot
  completes onboarding with `SellerService.update_seller_contact(tid)` (a
  no-field update that bumps `updated_at` only) when the seller answers or
  skips the email step. This includes the skip-both path. No schema change.
- Bot logic: `domains/webhooks/telegram_bot.py`. Pure update handling.
  Calls downward domains only: `SellerService` from `domains.identity` and
  item count through the existing `CatalogService` interface. Menu buttons
  for Day 2 and Day 3 send a placeholder reply. Group and channel updates
  are ignored; onboarding is private-chat only.
- Env: `TELEGRAM_BOT_TOKEN`, `TELEGRAM_WEBHOOK_SECRET` in `core/env.py` and
  `backend/.env.example` with empty placeholder values. Provisioned through
  Infisical `/Backend`.

# Verification Summary

- Automated: 35 webhook tests; full suite 1821 passed with 89.66% coverage
  (gate 88%); `ruff check .` clean; domain boundary tests green.
- Live (dev, real Telegram bot, dev Supabase): existing-seller `/start`
  recognition; menu display; Create Listing placeholder; repeated `/start`
  idempotence; service_role SELECT on `public.items` verified true; local and
  remote migration versions match; seven consecutive webhook deliveries
  returned HTTP 200.

# Known Recovery Limitations

1. **Completion detection is timestamp-based.** `updated_at != created_at`
   marks onboarding complete. Any future writer that touches a
   `telegram_sellers` row (for example an admin console adding `duitnow_id`)
   before onboarding finishes would make an incomplete seller look complete
   after TTL expiry. Safe today because `SellerService` is the only writer;
   revisit if a second writer appears (an `onboarding_completed` boolean
   would remove the coupling and needs schema approval).
2. **Claim lapse under extreme latency.** The in-flight claim TTL is 600 s.
   Processing longer than that lets a Telegram retry run concurrently with
   the first attempt. Onboarding handlers are idempotent, so the worst case
   is a duplicate prompt message.
3. **Partial side effects on failure.** If a Telegram message sends but a
   later state write fails, the claim releases and the retry re-runs the
   handler. State converges (upserts are idempotent, state is overwritten),
   but the seller may see a duplicated prompt message.

# Implementation Files

- `backend/core/env.py`
- `backend/.env.example`
- `backend/domains/webhooks/telegram_client.py`
- `backend/domains/webhooks/telegram_state.py`
- `backend/domains/webhooks/telegram_bot.py`
- `backend/domains/webhooks/routes.py`
- `backend/tests/test_telegram_webhook.py`
- `docs/api/openapi.json` (regenerated via `mise run docs:openapi`)
