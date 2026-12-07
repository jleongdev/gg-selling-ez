---
id: SPEC-084
title: Buy Now, Chat Payment Card, and Telegram Seller Q&A
status: complete
priority: high
tags: [frontend, backend, telegram, billing, chat]
assigned: terry
---

# Context and Objectives

E2E testing on dev and prod found these defects:

- The storefront showed mock `demo-*` items when the catalog was empty. The backend has no rows for them, so the AI could not create a payment link.
- The link guard accepted any active link of the buyer. The AI re-sent a link for a different item.
- The chat showed a payment link as plain text, not a buy action.
- Streaming showed two bubbles. AI bubbles started with a blank line. Focus left the input after each send.
- Signed-in pages stayed on "Loading…" when the session resolved during the first fetch.
- Stripe redirected to `/checkout/success` and `/checkout/cancel`, which did not exist.
- The Telegram bot ignored text at the `published` step. At idle steps, it sent the menu and did not answer the question.
- The Telegram webhook pointed to a dead ngrok tunnel, so prod got no updates.

# Acceptance Criteria

- The storefront shows only real items.
- With an item in context, the guard keeps only that item's issued link.
- A Stripe link in chat renders as a "Deal agreed" card with a "Buy now · RM X" button.
- The product page and chat header show a Buy now button. It charges the negotiated price when one exists.
- Show the public price, authorized discount, and savings in chat. Use the buyer's server-side quote after reload.
- Compare the displayed price with the current server price before opening checkout. Request confirmation again if the price changed.
- `/checkout/success` confirms through `POST /payment/confirm-payment`. `/checkout/cancel` exists.
- A registered seller at `menu`, `done`, `published`, or no state gets an AI answer and the menu buttons.
- The bot webhook points to `https://api.gg-selling-ez.app/webhooks/telegram` with the prod secret.

# Technical Design and Contracts

- `link_guard.issued_payment_urls`: return only the pending link for `(user_id, item_id)` when `item_id` is set.
- `telegram_listing.answer_seller_question`: one ILMU turn with the seller's listings as facts. On failure, send a fallback and the menu.
- `auth-context`: call `queryClient.resetQueries()`, not `clear()`, on identity change.
- `hooks/use-buy-now.ts`: `POST /payment/checkout`, then redirect to Stripe.
- No new routes. No migrations.

# Implementation Files

- `backend/domains/negotiation/link_guard.py`
- `backend/domains/webhooks/telegram_bot.py`, `telegram_listing.py`
- `frontend/components/chat/message-content.tsx`
- `frontend/app/items/[id]/page.tsx`, `frontend/app/items/[id]/chat/page.tsx`
- `frontend/app/checkout/success/page.tsx`, `frontend/app/checkout/cancel/page.tsx`
- `frontend/hooks/use-buy-now.ts`, `use-item.ts`, `use-catalog.ts`, `frontend/lib/auth-context.tsx`, `frontend/lib/chat.ts`
