---
id: SPEC-085
title: Sign-up Confirmation, Buyer Onboarding, and Saved Delivery Details
status: complete
priority: high
tags: [backend, frontend, identity, billing, negotiation, supabase]
assigned: terry
---

# Context and Objectives

The sign-up confirmation link opened the storefront with no message and no session. In prod, Supabase sent its default email, and the `?code=` link landed on the homepage.

Objectives:

- Sign the buyer in only in the browser that registered.
- Show the buyer what happened in every case.
- Collect delivery details once, as an optional step.
- Make the sales agent confirm saved details after payment instead of asking for each field.
- Restyle the auth emails with the storefront brand.

# Acceptance Criteria

- Same browser: the link signs the buyer in. `/confirm` shows "Your email has been confirmed" and counts down 3, 2, 1. Then it opens `/onboarding`.
- Other browser: no session opens. `/confirm` shows "Your email has been confirmed. Please sign in to continue".
- Both `?code=` (PKCE, default template) and `?token_hash=` (our templates) links work.
- `/?code=` on the homepage forwards to `GET /auth/callback`.
- `/onboarding` saves name, phone and address, or records a skip.
- After payment, the first message shows saved details and asks for confirmation. When none are saved, it asks for them.
- The agent calls `get_saved_shipping_details` before it asks for any detail.
- Shop pages say "sales agent", not "AI".
- The header shows an account button (display name, else email) that opens `/profile`.
- `/profile` has separate sections, each with its own save button:
  - Name.
  - Delivery details.
  - Email: needs the current password. The address changes only after the confirmation link.
  - Password: needs the current password, at least 8 characters, and a value different from the current one. Other sessions sign out.

# Technical Design and Contracts

- `POST /auth/register` sets `nl_signup`, an httpOnly cookie with `{v: PKCE verifier, e: email}` and a 24-hour TTL.
- `GET /auth/callback`:
  - `?code=`: exchange it with the `nl_pkce` verifier, then the `nl_signup` verifier. With no verifier, land on `/confirm?status=confirmed` without a session.
  - `?token_hash=&type=signup`: verify it. Open a session only when `nl_signup.e` matches the user email.
- `GET|PUT /user/{user_id}/shipping-profile`: `{recipient_name, phone, shipping_address, onboarded}`. PUT accepts `skip`. It writes only non-blank fields.
- Migration `20261207000000_buyer_shipping_profile.sql` adds `recipient_name`, `phone`, `shipping_address` and `onboarded_at` to `user_profiles`.
- `IdentityService.get_shipping_profile` and `save_shipping_profile`. Billing (level 2) and negotiation (level 3) call them downward.
- `config.toml`: `[remotes.prod]` now points at `gg-selling-ez-prod`.

# Implementation Files

- `backend/domains/identity/auth_routes.py`, `user_session.py`, `routes.py`, `services.py`
- `backend/core/env.py`, `backend/core/schemas.py`
- `backend/domains/billing/fulfillment.py`
- `backend/domains/negotiation/tools/payment.py`, `bot.py`, `config.py`
- `frontend/app/confirm/page.tsx`, `frontend/app/onboarding/page.tsx`, `frontend/app/profile/page.tsx`
- `frontend/lib/profile.ts`, `frontend/lib/account.ts`, `frontend/components/layout/site-header.tsx`
- `frontend/components/auth/auth-code-forwarder.tsx`
- `supabase/templates/*.html`, `supabase/config.toml`, `supabase/migrations/20261207000000_buyer_shipping_profile.sql`
