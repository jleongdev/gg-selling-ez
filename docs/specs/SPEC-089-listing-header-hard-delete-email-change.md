---
id: SPEC-089
title: Listing Description Header, Telegram Hard Delete, and Email Change Links
status: complete
tags: [backend, frontend, telegram, identity]
---

# Context and Objectives

- Generated descriptions open with "Product Name: … / Category: … / Description:". The title and category already show on the listing.
- Deleting a listing in Telegram only set `deleted_at`. The row stayed in Supabase.
- On prod, an email change sent mail to the current address only. Supabase's built-in mailer delivers only to project team addresses. Its `?code=` link also could not be redeemed.

# Acceptance Criteria

- New descriptions start with the description text, in all three languages.
- The storefront hides the header on existing listings.
- Telegram Delete removes the row when the listing has no orders.
- A listing with orders is soft-deleted. `orders.item_id` cascades, so a hard delete would erase the buyer's order.
- An email change sends one link to each address from our mailer. Each link works once, for 60 minutes. No address or code appears in a URL.
- After one link, `/profile` says to open the other one. After both, it says the address is updated.

# Technical Design and Contracts

- `core/listing_text.strip_listing_header` removes leading field lines and the description label (EN, MS, ZH). The Telegram draft step applies it. `frontend/lib/items.stripListingHeader` mirrors it for display. Both prompts forbid the header.
- `CatalogService.delete_item_for_seller(..., hard=bool)`. The Telegram adapter passes `hard=True` when `BillingService.list_orders_for_items` is empty.
- `domains/identity/email_change.py`:
  - `admin.generate_link` with `email_change_current` and `email_change_new` creates the two tokens.
  - The current address verifies with `hashed_token`.
  - The new address verifies with `email_otp` plus the new address. Its `hashed_token` does not verify (tested on dev).
  - Each link id maps to its params in Redis (`email_change_link:{id}`, 1 hour TTL), and Redis deletes the id on use.
- `GET /auth/callback?type=email_change&change=<id>`:
  - partial → `/profile?status=email_change_pending`
  - complete → `/profile?status=email_updated`
  - unknown id → `/login?error=link_invalid`
- If our mailer fails, `PUT /user/{id}/email` falls back to Supabase's `update_user`.

# Implementation Files

- `backend/core/listing_text.py`, `backend/domains/webhooks/telegram_listing.py`, `backend/domains/negotiation/tools/image_analyzer.py`
- `backend/domains/catalog/services.py`
- `backend/domains/identity/email_change.py`, `routes.py`, `auth_routes.py`, `backend/core/email_service.py`, `backend/templates/emails/email_change.html`
- `frontend/lib/items.ts`, `frontend/app/profile/page.tsx`, `frontend/lib/i18n.tsx`
