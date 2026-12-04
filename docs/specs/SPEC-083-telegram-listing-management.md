---
id: SPEC-083
title: Telegram Listing Management — Check Status, Edit, Delete
status: in-progress
priority: high
tags: [backend, telegram, catalog, ownership]
assigned: jackson
---

# Purpose

Replace the three Day 1 placeholder buttons (Check Status, Edit Listing,
Delete Listing) with real management flows over the seller's own listings,
orchestrated through the existing Telegram conversation state and the
existing `CatalogService` seller-scoped methods.

# Scope

Backend only, inside `domains/webhooks/`. No new tables, no migrations, no
frontend changes, no shared-service contract changes.

# Non-Goals

Buyer negotiation changes, payment flows, storefront rendering.

# Dependencies

SPEC-081 webhook (secrets, dedup, private-chat isolation) and SPEC-082
conversation state and review keyboard patterns. `CatalogService.list_items_by_seller`
(seller-scoped list), `update_item_for_seller` / `delete_item_for_seller`
(both fail-closed on `seller_telegram_id`), `get_item_seller_telegram_id`
(ownership verification), `FRONTEND_URL`.

# Architecture

- Handlers live in `telegram_listing.py` alongside the listing flow; the bot
  routes `menu:status` / `menu:edit` / `menu:delete` there when the seller
  has items. No new services; ownership is enforced by the seller-scoped
  methods themselves (they filter on `seller_telegram_id`) and re-verified
  with `get_item_seller_telegram_id` before destructive or corrective steps.
- Check Status: lists the seller's non-deleted items with name, price,
  status and storefront URL per item.
- Edit Listing: pick an item (numbered list) → pick a field (name,
  description, condition, price) → supply the new value (free text, same
  validation as the listing flow) → confirmation summary → commit via
  `update_item_for_seller`. Private `min_price` is NOT editable through
  Telegram and never displayed; the public price edit uses the existing
  Decimal validation. Editing regenerates nothing — the storefront reads
  the updated row directly.
- Delete Listing: pick an item → explicit confirm/cancel keyboard →
  soft-delete via `delete_item_for_seller`. No confirm, no delete.

# Security Requirements

- Seller ownership: every read is seller-scoped; every write goes through
  the `*_for_seller` methods which filter on `seller_telegram_id`.
- Private `min_price` never appears in any Telegram message, status output,
  or edit payload.
- State steps are per-chat in the SPEC-081/082 Redis state, isolated by
  chat id; stale callbacks are rejected by comparing the stored item id.

# Failure Recovery

- Unknown item / not owned: "not found among your listings" message; flow
  returns to the menu; nothing mutated.
- Update returning None (not owned or deleted): same handling.
- Cancellation at any step returns to the menu without changes.

# Acceptance Criteria

- [ ] Check Status lists each of the seller's non-deleted items with name,
      price, status and storefront URL.
- [ ] A seller with no items gets a "no listings" message and the menu.
- [ ] Edit Listing lets the seller pick an item, pick a field, supply a new
      value, see a confirmation summary, and confirm; the update commits via
      `CatalogService.update_item_for_seller` only after confirmation.
- [ ] Price edits validate as positive Decimal and reject invalid input.
- [ ] Editing a listing the seller does not own is impossible: the item
      picker only lists the seller's own items, and the ownership check
      re-verifies before commit.
- [ ] Delete Listing requires explicit confirmation; cancelling mutates
      nothing; confirming soft-deletes via `CatalogService.delete_item_for_seller`.
- [ ] After a successful edit or delete, the bot fetches the seller's
      CURRENT listings fresh from the database (never the picker snapshot)
      and shows the updated count with name, price, status and URL per
      listing; deleted listings are excluded by the seller-scoped query.
- [ ] The post-commit message offers Edit Listing, Delete Another Listing
      and Back to Main Menu buttons; an empty remaining list shows the
      no-listings message with the same keyboard.
- [ ] Successful management callbacks return handled=True so the bot never
      falls through to the legacy placeholder.
- [ ] Deleting a listing the seller does not own is impossible (same
      seller-scoped picker + ownership re-verification).
- [ ] `min_price` never appears in any management message or payload.
- [ ] Stale state (unknown item id in an expired/rewritten flow) is rejected
      safely and returns to the menu.
- [ ] SPEC-081/082 behaviour unchanged: all existing tests pass.
- [ ] Registry, ruff, migration validation, coverage gate stay green.

# Test Plan

Extend `tests/test_telegram_listing_agent.py`: status listing (with items,
without items, ownership scoping via the seller-scoped mock), edit flow
(item pick, field pick, validation, confirmation, commit payload, ownership
rejection), delete flow (confirm, cancel, ownership rejection), min_price
absence, stale-state handling. Existing suites unchanged.

# Known Limitations

- Trilingual content is not editable through the management flow yet (only
  name/description/condition/price); translations stay as originally
  published until a future revision.
- The storefront caches items briefly (`invalidate_item_cache` handles the
  item row on update/delete).

# Implementation Status

- [x] SPEC-083 registered (SPEC-082 highest before this file).
- [ ] Implemented and verified (TDD).
