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
- [x] (A) BUG-004: market valuation display distinguishes heuristic
      estimates from live search evidence, and the reasoning explains how
      seller facts were considered. Recommendations stay advisory.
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
- [ ] (L) BUG-009: an album of up to 4 photos is fully buffered. Root cause
      confirmed: the album leader auto-started analysis after a fixed 2s
      sleep, racing concurrent serverless webhooks (prod latency > window)
      and publishing incomplete albums. Fixed: every album update merges the
      Redis list idempotently; analysis starts ONLY from the explicit
      Analyse button; the settle sleep is removed (no untracked background
      wait). Live: 4-photo album from an iPhone.

# Known Limitations

- The `preferred_language` migration must be applied by Terry's pipeline
  before this feature works against a real database; the bot degrades to
  the language prompt for sellers whose preference cannot be persisted.
- AI drafting quality in zh/ms depends on ILMU endpoints (as before).
- Button labels are localized but callback data is English and stable.

# Implementation Status

- [x] SPEC-086 registered. Renamed from SPEC-084 after an upstream
      numbering collision (upstream SPEC-084 = Buy Now and Seller Q&A,
      SPEC-085 = Signup Confirmation and Buyer Onboarding).
- [ ] Implemented and verified (TDD); live testing pending.
