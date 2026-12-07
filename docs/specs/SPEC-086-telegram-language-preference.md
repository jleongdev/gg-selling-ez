---
id: SPEC-086
title: Telegram Multilingual Language Preference
status: in-progress
priority: high
tags: [backend, telegram, i18n, identity]
assigned: jackson
---

# Purpose

Let each seller choose a preferred language (en / zh / ms) at first contact
and use it for the entire Telegram conversation — instead of always sending
trilingual drafts. The storefront keeps its independent trilingual display;
all three translations are still generated before publication.

# Scope

Backend only, inside `domains/webhooks/` plus one additive migration adding a
`preferred_language` column to `telegram_sellers`. No storefront, payment or
infrastructure changes.

# Dependencies

SPEC-081/082/083 (webhook, conversation flows, listing management).
`SellerService` (registration, contact persistence). Redis conversation
state. `analyze_listing`/`_translate_draft` for generation.

# Architecture

- **Persistence:** new `preferred_language text` column on
  `telegram_sellers` (additive migration, Terry-approved before applying;
  default NULL = not yet chosen). Written through a new additive
  `SellerService.set_seller_language(tid, language)` read via the existing
  `get_telegram_seller`. Language survives Redis expiry and restarts.
- **Selection:** `/start` for a seller without a saved preference shows the
  trilingual language prompt with three inline buttons (`lang:en`,
  `lang:zh`, `lang:ms`). Selection stores the preference and continues
  registration in that language. Returning sellers with a preference skip
  selection; returning sellers without one are prompted without
  re-registering. `/language` command and a main-menu Change Language
  button re-prompt and preserve any in-flight draft/registration progress.
- **Localization:** central `LOCALIZATION` dictionaries in
  `telegram_listing.py` for every deterministic message (welcome, consent,
  contact prompts, menu, photo instructions, progress, drafts, review,
  min-price, publish, status/edit/delete, errors). Callback identifiers stay
  language-independent; only labels are localized.
- **Single-language drafting:** the canonical draft is generated in the
  seller's language (via the existing pipeline `language` parameter);
  only ONE draft message is shown. Edits are interpreted in all three
  languages (AI) and the reply is in the seller's language. Translations
  for the other two languages are generated ONLY once, after approval,
  before publication — via the existing `_translate_draft`.
- **Conversation language vs storefront:** independent; the catalog stores
  en/zh/ms regardless of the conversation language.

# Security Requirements

All SPEC-081/082/083 guarantees unchanged: webhook secret, dedup, private-chat
isolation, DB-as-source-of-truth registration, ownership checks, min_price
confidentiality, publication idempotency (PK + claim marker).

# Failure Recovery

- Failed translation before publication: existing honest fallback + Regenerate
  button; publication blocked while any variant is untranslated (labelled,
  retry offered) so no misleading translations are published.
- Unknown `lang:*` callback: re-prompt.
- Language change mid-draft: state preserved; the draft's presentation
  language changes; approval is invalidated (revision bump) so stale
  approvals cannot publish.

# Acceptance Criteria

- [ ] First-time `/start` shows the trilingual language prompt with three
      inline buttons (English / 中文 / Bahasa Melayu).
- [ ] Selection in each of the three languages persists and continues
      registration in the chosen language.
- [ ] Returning sellers with a saved preference resume in it without a
      prompt; returning sellers without one are prompted without
      re-registration.
- [ ] If the seller record is absent, `/start` replaces cached workflow state.
      The bot shows the language picker.
- [ ] If the seller record exists, `/start` uses the saved language.
      A returning seller can choose a missing preference without registering again.
- [ ] The preference survives Redis conversation-state expiry (stored in
      the database, re-read on `/start`).
- [ ] Registration consent, prompts, menus, photo instructions, progress,
      draft, review, min-price, publish, management and error messages are
      all delivered in the selected language from the localization
      dictionaries (deterministic — no AI calls for fixed strings).
- [ ] Only ONE listing draft message is displayed per revision, in the
      seller's language; market value and suggested price shown once.
- [ ] Natural-language edit instructions are understood in en/zh/ms and the
      response is in the seller's language; unaffected facts preserved.
- [ ] All three translations are generated and stored after approval and
      before publication; consistent facts and the approved public price
      across variants; `min_price` never exposed.
- [ ] `/language` command and Change Language menu button switch the
      preference, immediately localize the UI, preserve any in-flight draft
      and progress, invalidate stale approvals (revision bump), and never
      duplicate publication or re-run registration.
- [ ] Invalid language selection re-prompts safely.
- [ ] Cross-seller language isolation (per-telegram_id storage).
- [ ] All SPEC-081/082/083 regression tests pass unchanged.
- [ ] Pricing invariant enforced at edit: a new public price below the
      listing's actual private minimum (fresh DB read) is rejected with a
      private explanation; no mutation. (A)
- [ ] Edit confirmation displays current value, proposed value and the
      storefront warning; unchanged values cause no mutation. (A)
- [ ] After min-price entry, a final publication summary (product, public
      price, private minimum, buyer-privacy note) is shown with Publish
      Listing / Edit Details / Cancel; publication happens only after that
      explicit authorization, bound to the summary revision; stale
      authorization is rejected; Edit Details preserves draft + photos. (A)
- [ ] Publication failure returns to the valid summary (retry without
      re-approval) with a localized error. (A)
- [ ] Approval keyboard attaches to the final message of the review flow
      (intro has no keyboard; long descriptions split with the keyboard on
      the last fragment); exactly one active approval keyboard. (A)
- [ ] Registry, ruff, migration validation, coverage gate stay green.

# Test Plan

Extend `tests/test_telegram_listing_agent.py`: first-time selection for all
three languages; returning-seller persistence; no-preference prompt;
preference surviving Redis expiry; change-language mid-draft (draft and
approval preserved); localized menus/messages per language; single-draft
assertions; multilingual edit instructions; translations stored before
publication; price consistency; invalid selection; cross-seller isolation;
stale callbacks; existing suites unchanged.

# Conversational Assistant Enhancements (BUG-001..009 round)

Acceptance criteria added after live testing on Dec 7. Marked (A)/(L) as
before; (L) items await live verification.

- [ ] (A) BUG-001: photo ingestion accepts image attachments (photos and
      documents) with format/size validation; unsupported files get a
      meaningful localized error. Live: HEIC from an iPhone.
- [x] (A) BUG-002/003: seller-stated condition, usage duration, defects and
      accessories from captions are captured as structured seller facts,
      merged into the canonical description, preserved across edits, and
      available to questions and valuation reasoning.
- [x] (A) BUG-004: Show market values as estimates. Mark unavailable estimates explicitly.
      Keep valuation sources internal and recommendations advisory.
- [x] (A) BUG-005/007: questions are classified and answered directly from
      the draft and seller facts without mutating the draft or regenerating
      the description (revision unchanged).
- [x] (A) BUG-006: only the seller's language draft is displayed; hidden
      storefront translations never appear — including in the
      `_refresh_translations` fallback; Regenerate makes a hidden variant
      visible once (explicit seller action) and tracks it for in-place
      editing.
- [x] (A) BUG-008: unverifiable marketing claims (BPA-free, leak-proof,
      24-hour, warranty, factory-sealed…) are stripped from AI descriptions
      unless the seller stated them.
- [ ] (L) BUG-009: keep every photo in an album of up to four.
      The album leader starts analysis once.
      Merge late album photos into the draft and retain them for publication.
      Verify this flow with a four-photo album on a live bot.

# Conversational Assistant Round 2 (BUG-010..019, Dec 7)

- [x] (A) BUG-010: all seller-facing messages, errors and confirmations are
      served from the localization dictionaries in en/zh/ms; the ship-flow
      messages are localized too.
- [x] (A) BUG-002/003: seller facts (condition, usage duration, defects,
      accessories) captured from captions and conversation, included in the
      first draft, preserved across edits, and replaced (not accumulated)
      when the seller corrects them.
- [x] (A) BUG-005/007: questions are classified separately from edits and
      answered directly with zero draft mutation; no regeneration on
      questions.
- [x] (A) BUG-013: the seller's message is never echoed; when the AI returns
      the seller's own text or an empty answer, the localized clarification
      prompt is sent instead.
- [x] (A) BUG-016: edited descriptions preserve line breaks and bullet
      formatting; Terry's header removal is retained.
- [x] (A) BUG-017: draft cancellation is an explicit two-step destructive
      action ("Discard Listing" → confirmation with Discard / Keep Editing);
      registration and published listings are untouched.
- [x] (A) BUG-019: the publication summary includes photos count, condition,
      seller-confirmed details, valuation, public price and the private
      minimum (labelled private); keyboard after the complete summary.
- [x] (A) BUG-004: valuation display and reasoning distinguish live search
      evidence from heuristic estimates and reference seller facts.
- [ ] (L) All of the above across en/zh/ms live conversations.

# Known Limitations

- The `preferred_language` migration must be applied by Terry's pipeline
  before this feature works against a real database; the bot degrades to
  the language prompt for sellers whose preference cannot be persisted.
- AI drafting quality in zh/ms depends on ILMU endpoints (as before).
- Button labels are localized but callback data is English and stable.

# Integration audit

- Localize registration, progress, review, and management replies in the selected language.
- Preserve the language and draft data across workflow transitions.
- Bind publication to the current draft, prices, and final review.
- Keep each seller update isolated from concurrent updates in the same chat.

# Live test corrections

- Recognize an explicit selling price in a photo caption.
- Ask the seller to confirm ambiguous caption prices.
- Keep the market recommendation separate from the public price.
- Use confirmed condition and usage in every listing language.
- Accept edits during final review. Show a new preview and invalidate the previous publication button.
- Keep English in the item columns. Keep Chinese and Bahasa Melayu in the storefront translations.

- See SPEC-054 for buyer negotiation and checkout after Telegram publication.
- Use the latest buyer-specific quote for storefront pricing and both checkout paths.
- Refund a completed stale checkout before marking the item sold. Keep valid payment retries idempotent.
- Route buyer offers and confirmations through server pricing before invoking the model.
- Issue or reuse checkout only for the current authorized quote. Read paid and shipped status from verified orders.
- BUG-027: Use the configured storefront host and port in Telegram publication links.
- Use localized links in publication, listing menus, and seller answers. Keep the public listing button for deployed storefronts.
- Use a development-only loopback redirect for `localhost` links. Open the listing on its configured port and cookie host.
- Show the configured development URL on its own line for copying.

# Implementation Status

- [x] SPEC-086 registered. Renamed from SPEC-084 after an upstream
      numbering collision (upstream SPEC-084 = Buy Now and Seller Q&A,
      SPEC-085 = Signup Confirmation and Buyer Onboarding).
- [ ] Implemented and verified (TDD); live testing pending.
