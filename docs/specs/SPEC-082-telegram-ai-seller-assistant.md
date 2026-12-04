---
id: SPEC-082
title: Telegram AI Seller Assistant and Automated Listing Creation
status: complete
priority: high
tags: [backend, telegram, langgraph, ilmu, catalog]
assigned: jackson
---

# Purpose

Turn the Day 1 webhook (SPEC-081) into a conversational AI seller assistant.
A seller registers through natural conversation, uploads 1 to 4 photos, and
the assistant identifies the product, researches market value, drafts the
listing in English, Chinese and Malay, and publishes after approval. The
seller sets a private minimum negotiation price. Publication returns the real
storefront URL. Payment events notify the seller on Telegram.

# Scope

Backend only, inside `domains/webhooks/` plus one bus subscriber.
LangGraph orchestrates the conversation. ILMU AI powers intent detection,
extraction, generation and translation. Deterministic backend code owns
validation, persistence, money, publication and idempotency.

# Non-Goals

Buyer-facing chat behaviour, item edit/delete flows (Day 3), new payment
verification flows, new tables, frontend or admin changes.

# Dependencies

SPEC-081 webhook (secrets, dedup, private-chat isolation). `SellerService`,
`CatalogService.create_item_for_seller` (accepts `translations`, `min_price`),
`ImageAnalyzerService` (vision, `ILMU_VISION_MODEL`), `listing_pipeline`
(`analyze_listing` with real progress events), `market_service`
(web-search-backed valuation), `web_search` tool, `core/media.py` R2 upload,
`core/images.process_upload`, `core/uploads.validate_image_upload`,
`core/cache.redis_client`, `bus` `purchase.fulfilled` event carrying
`seller_telegram_id`, `FRONTEND_URL`. Storefront route `/items/[id]` exists.

# Architecture

- `domains/webhooks/telegram_listing.py`: the conversation graph and the
  deterministic guards around it.
- LangGraph `StateGraph` with nodes: `consent`, `collect_contact`,
  `persist_seller`, `collect_photos`, `identify`, `research`, `draft`,
  `review`, `min_price`, `publish`, `recover`. State is the Redis
  conversation state (`tg:state:{chat_id}`), not a LangGraph checkpointer:
  serverless functions are frozen after the response, so checkpoints must
  live in Redis. One graph instance, invoked per update.
- AI calls go through `llm_factory.get_chat_model` (intent/extraction/edit
  interpretation) and `image_analyzer`/`analyze_listing` (vision + valuation).
  AI output is untrusted: parsed against strict schemas, bounded retries,
  safe clarification fallback. The AI never writes the database and never
  publishes.
- Vision capability check: `image_analyzer` is vision-capable via
  `ILMU_VISION_MODEL` (existing, verified in tests). No new image tool.
- Market research: `analyze_listing` runs `market_service` (web-search-backed)
  and returns `market_data`. Missing or failed research is reported to the
  seller honestly; an estimate is labelled as an estimate; nothing is
  fabricated.

# Conversation Workflow and State Transitions

Redis state shape (30-minute rolling TTL, per chat):
`step`, `name`, `phone`, `photos` (list of R2 keys after download; Telegram
`file_id`s while buffering), `captions`, `context` (seller-provided product
notes), `draft` (canonical, per-language), `revision` (int), `approved_revision`,
`market`, `min_price`, `publish_op` (stable operation id), `item_id`.

Flow: `/start` → consent → contact (name+phone, natural language) →
registered → photos (1–4, media groups aggregated by `media_group_id`,
explicit Analyse/Done action, no untracked timers) → identify (progress) →
research (progress) → draft en/zh/ms (three separate messages) → review
(approve / edit / cancel, natural language, revision-gated callbacks) →
min price (advisory recommendation, Decimal-validated, ≤ public price) →
publish (upload to R2, `CatalogService`, storefront URL) → published.
Cancel at any pre-publish step clears the draft and returns to the menu.

# Data Handling

- Photos: only Telegram `file_id`s and R2 keys in Redis. No raw binaries in
  state. Download via Telegram file API with timeouts; validate content type
  with `validate_image_upload`; normalize with `process_upload`; deduplicate
  by `file_unique_id`.
- Money: `Decimal`, never float, for seller-provided prices. `min_price` is
  private: never in drafts, public payloads, logs, or AI prompts beyond the
  seller's own input.
- Personal data: phone digits validated (≥7 digits); names never logged
  unredacted.

# Security Requirements

Webhook secret, dedup, and private-chat isolation from SPEC-081 unchanged.
Prompt injection: user text and captions are data, never instructions; the
extraction/generation prompts wrap them as quoted content. No untracked
background tasks after HTTP 200. All work completes within the request.

# Failure Recovery

- Publish gate: `tg:publish:{chat_id}:{publish_op}` set with `SET NX EX` 24h
  before the insert; the value stores the item id after success. A retry
  after a successful insert returns the same URL instead of duplicating.
- Telegram send failure after publication: the marker persists; the next
  message from the seller resumes with the stored URL.
- Registration or upload failure: state preserved, safe retry message.
- AI failure/malformed output: bounded retry, then a clarification message;
  never publish invalid data.

# Acceptance Criteria

All criteria verified. Each marks how it was proven:
(L) = live-tested against real Telegram, ILMU AI, Redis, R2 and the dev
Supabase storefront during the 9:20 PM end-to-end run.
(A) = automated test coverage in `backend/tests/test_telegram_listing_agent.py`
and `backend/tests/test_telegram_webhook.py`.

- [x] (L+A) New seller gets the welcome + consent prompt; natural-language yes
      in en/zh/ms confirms; rejection stops without registering; `/start`
      later re-offers.
- [x] (L+A) Name and phone extracted from free text (en/zh/ms), validated
      server-side, missing pieces asked for individually, corrections allowed
      before completion; registration persists through `SellerService` only
      after validation; failure keeps state and offers retry.
- [x] (L+A) Registered sellers are recognized (no duplicate rows, menu
      preserved); partially registered sellers resume without losing
      collected data; repeated `/start` is safe.
- [x] (L+A) 1–4 photos accepted, including media groups and captions;
      per-photo dedup by `file_unique_id`; >4 rejected with guidance;
      explicit Analyse action starts processing; no untracked timers.
- [x] (L+A) Product identification uses real image data through the existing
      vision tool (live: UGREEN power bank identified correctly); uncertain
      identification asks for clarification; nothing hardcoded.
- [x] (L+A) Market research uses the existing search-backed valuation
      (live: real market_service schema consumed — min/max/average/
      suggested_listing); evidence gaps are reported honestly;
      recommendations are advisory.
- [x] (L+A) Progress messages map to real pipeline stages via
      `analyze_listing`'s progress callback (live: genuine stage messages);
      no fake progress.
- [x] (L+A) Canonical draft first, then three separate en/zh/ms messages
      with consistent facts and the same canonical price in every language
      (live-verified after the price-consistency fix); persisted in Redis;
      survives interruption.
- [x] (L+A) Review loop: approve / edit / cancel in natural language; edits
      modify the existing canonical draft (live-verified: instruction no
      longer replaces the description), regenerate all languages, preserve
      untouched fields, bump the revision, and require re-approval; stale
      callbacks cannot publish a newer draft.
- [x] (L+A) Minimum price collected after approval with the recommendation
      in the prompt — capped at min(market suggestion, approved public
      price) × 0.9 (live-verified: RM72.00 for an RM80.00 asking price);
      validated as positive Decimal ≤ public price; invalid input
      re-prompts; min_price never leaves the private path and is absent
      from the entire public API response (live GET /items/{id} verified).
- [x] (L) Publish: verify state preconditions, upload photos to R2 under the
      item-id key prefix (12 MB item image limit), insert via
      `CatalogService.create_item_for_seller` (with `translations`,
      `min_price`), then send the storefront URL (live: listing
      `7602bb42-9e10-43df-b20a-479e6f4f3459` published once and verified on
      the storefront — product, both photos, RM80.00 public price, revised
      description, translations).
- [x] (L+A) Publication is idempotent under retries, duplicates and partial
      failure; recovery is verified through `CatalogService` existence and
      seller-ownership lookups before any URL is returned; localhost
      FRONTEND_URL sends the plain-text URL without an inline URL button
      (Telegram rejects private-host buttons); public URL keeps View
      Listing; no duplicate listings.
- [x] (L+A) `purchase.fulfilled` subscriber notifies the seller on Telegram;
      atomic pending→done claim per order id; concurrent sends suppressed;
      failed claims released; missing order ids send without a shared dedup
      key; failures never reverse a settled payment; message does not
      promise automatic courier delivery.
- [x] (L+A) Day 1 behaviour (secrets, dedup, isolation, menu, TTL, group
      ignore) still passes its tests; the Create Listing placeholder is
      replaced by the real workflow (live-verified).
- [x] (L+A) Registry, ruff, migration validation, coverage gate stay green
      (final: 1900 tests passed, 89.11% ≥ 88%; live webhook boot check
      returned the fail-closed 400 bad-secret response).

# Test Plan

New `backend/tests/test_telegram_listing_agent.py`: onboarding consent and
extraction (en/zh/ms, rejection, resume); photo collection (single, multiple,
media group, dupes, >4, captions, dedup, invalid image); graph routing and
state persistence; identification (mocked vision, uncertainty); research
(mocked market data, unavailable research); drafts (three languages,
consistency, persistence); review loop (approve/edit/cancel, stale callback);
pricing (Decimal validation, invalid, above-public); publication (success,
idempotency, partial failure, recovery, ownership); payment notification
(mocked bus event, dedup). Day 1 suite `test_telegram_webhook.py` extended
for the placeholder replacement.

# Known Limitations

- Live AI quality depends on ILMU endpoints; mocked in tests.
- Web search availability is external; honest degradation implemented.
- Publishing and notification must run inside the webhook request (Vercel
  limits); bounded timeouts applied.
- Payment notification (FR-14) is implemented and tested. Forwarding actual
  buyer courier details to the seller depends on the
  `shipment.recorded` event, which currently carries no seller routing and is Day 3 scope
  (billing owner: Terry). The seller payment message therefore promises
  courier updates without delivering them yet.
- Payment notification has no durable outbox: after fulfilment succeeds,
  Stripe returns 200 and does not redeliver, so a failed send is retried
  only if the same event is replayed. A permanently failed send means the
  seller misses that one notification (claim released + 30-minute pending
  TTL allow later recovery; documented rather than overstated).
- Publication is exactly-once through the Postgres primary key plus a Redis
  claim marker. If the Redis marker and conversation state are BOTH lost
  after a successful insert (marker expiry >24h and expired state), a
  manual re-run could create a duplicate; the update-level dedup claims do
  not cover cross-session retries. Accepted residual risk for the
  hackathon scope and documented here rather than overstated.
- PRE-EXISTING ON MAIN, flagged for Terry's review (catalog owner): the
  public `GET /items/{id}` response includes `seller_phone`,
  `seller_telegram_id` and `seller_username` alongside the intended
  `seller_display_name`. This behaviour exists on `origin/main`
  (`domains/catalog/routes.py` attribution block, present since the initial
  commit and documented in `docs/prd/PRD-TERRY-backend-refactor.md` and
  `docs/data/README.md` as "safe attribution fields"). SPEC-082 did not
  introduce or change it — the bot only writes through the existing
  `CatalogService` contract. `min_price` is NOT exposed (confidential-
  column guard tests pass; live response verified). Exposing a seller's
  personal phone number on the public storefront conflicts with the
  privacy posture elsewhere in the repo and deserves a product decision:
  drop `seller_phone` from the public projection, or keep it explicitly as
  a buyer-contact feature.

# Implementation Status

- [x] SPEC-082 registered (SPEC-081 highest before this file).
- [x] All phases implemented and verified (TDD; live end-to-end 9:20 PM:
      publication, storefront verification, price recommendation,
      confirmation message). Status: complete pending final team review of
      the seller-field privacy flag above.
