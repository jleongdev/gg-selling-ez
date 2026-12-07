---
id: SPEC-087
title: Prod CSRF Cookie Domain and Telegram Album Photos
status: complete
tags: [backend, frontend, security, telegram]
---

# Context and Objectives

Two bugs occur on prod only.

- Chat messages and Sign out fail with "CSRF token validation failed". The API sets `nl_csrf` host-only on `api.gg-selling-ez.app`. Storefront JS on `gg-selling-ez.app` cannot read it, so it sends no `X-CSRF-Token`. Commit `5c5c65d` removed the shared domain default.
- A 4-photo album lists with 1 photo. Telegram delivers the album photos to the webhook one at a time. The first photo runs the analysis before the others arrive, and the bot rejects the late photos.

# Acceptance Criteria

- Prod sets the CSRF cookies with `Domain=.gg-selling-ez.app`.
- Localhost, IP hosts and shared-hosting suffixes (such as `vercel.app`) keep host-only cookies.
- `GET /auth/session` re-issues the cookie, so signed-in buyers recover after one page load.
- Sign out clears the local session even when the API call fails.
- Album photos that arrive after the draft exists go into that draft. Publish includes them.
- Concurrent delivery (dev poller) still analyses the album once.
- A registered seller with no open flow who sends photos starts a new listing.
- In any other flow, the bot sends one "Tap Create Listing" hint per album, not one per photo.
- The bot confirms the minimum price as soon as the seller sends it.
- The item page shows the seller name without a "Telegram seller" label.

# Technical Design and Contracts

- `core.env._shared_cookie_domain(FRONTEND_URL, API_BASE_URL)` returns the common parent domain, or None. `CSRF_COOKIE_DOMAIN` env still overrides it.
- The album list `tg:album:{chat}:{group}` lives 1 hour. The leader stores it as `state["album_key"]`.
- `merge_album_photos(state)` copies new photos from that list. It deduplicates by `file_unique_id` and caps at `MAX_PHOTOS`. Late photos and publish both call it.
- `process_update` routes a photo to the listing flow when its album matches `state["album_key"]`.

# Implementation Files

- `backend/core/env.py`
- `backend/domains/webhooks/telegram_listing.py`, `telegram_bot.py`
- `frontend/lib/auth-context.tsx`, `frontend/components/item/seller-badge.tsx`
- `backend/tests/test_cookie_domain.py`, `test_telegram_listing_agent.py`
