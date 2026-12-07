---
id: SPEC-088
title: Password Reset Email, Password Change Sign-out, and Storefront i18n
status: complete
tags: [backend, frontend, identity, i18n]
---

# Context and Objectives

- On prod, the forgot-password link did not open the reset form. Prod sends the default Supabase email, which returns `?code=`. The API kept no PKCE verifier, so the callback could not open a recovery session.
- A password change signs the buyer out on every device, including this one. The profile page said only other devices sign out.
- The storefront was English only. Every listing already has EN, MS and ZH text.

# Acceptance Criteria

- `POST /auth/password/forgot` emails a `token_hash` link from our mailer. The link works in any browser and opens `/reset-password`.
- An unknown address gets the same `{sent: true}` response and no email.
- When our mailer fails, the API falls back to the Supabase mailer.
- After a password change, a toast says "Your password has been changed. Logging out now…". It stays up, and the app signs out and opens `/login`.
- The header has an attached EN / BM / 中文 toggle to the left of Browse.
- The choice applies at once. It changes labels, dates, conditions and listing text. It persists in `localStorage`.
- Every page and component shows text only through `t()`. `bun run lint` runs `scripts/check-i18n.mjs` and fails on any untranslated string or missing locale key.
- English listing text comes from the top-level columns. `translations` holds only `ms` and `zh`, so English never falls back to Malay.
- API error details (English) show as-is in English. Other locales show the translated message for that kind of error (`serverMessage`).
- Chat tool statuses map to dictionary keys.

# Technical Design and Contracts

- `auth_routes._send_recovery_link`: `admin.generate_link(type="recovery")` returns `hashed_token`. The email links to `/auth/callback?token_hash=…&type=recovery`.
- `email_service.send_password_reset_email` renders `templates/emails/password_reset.html`.
- `frontend/lib/i18n.tsx`: `I18nProvider`, `useI18n()` → `{locale, setLocale, t}`, with typed dictionaries. Missing keys fall back to English.
- `formatDate` and `conditionLabel` take a locale. `localizedItem(item, locale)` picks the listing text.
- `lib/toast.tsx`: `duration: 0` keeps a toast open until dismissed.

# Implementation Files

- `backend/domains/identity/auth_routes.py`, `backend/core/email_service.py`, `backend/templates/emails/password_reset.html`
- `frontend/lib/i18n.tsx`, `frontend/components/layout/language-toggle.tsx`, `frontend/lib/format.ts`
- Storefront pages and components under `frontend/app` and `frontend/components`
- `frontend/app/profile/page.tsx`
- `frontend/scripts/check-i18n.mjs`, `frontend/package.json` (lint)
