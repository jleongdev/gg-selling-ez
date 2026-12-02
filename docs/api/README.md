# API Reference

The backend is a FastAPI modular monolith.
Read the machine-readable schema in [`openapi.json`](openapi.json) or open Swagger UI at `http://localhost:8000/docs` when running locally.
Run `mise run docs:openapi` after you add or change FastAPI routes.

---

## Authentication and CSRF

FastAPI manages all authentication server-side.
Do not install `@supabase/supabase-js` in the frontend.

1. **Buyer Sessions:**
   - FastAPI issues an httpOnly `nl_sid` session cookie and a readable `nl_csrf` cookie.
   - Send `credentials: 'include'` on every request.
   - Send the `nl_csrf` cookie value in the `X-CSRF-Token` header on every `POST`, `PATCH`, `PUT`, and `DELETE` request.
2. **Admin Sessions (dedicated Admin Console Vercel project):**
   - Admin login uses email, password, and email OTP 2FA.
   - FastAPI issues an httpOnly `admin_sid` cookie and a readable `csrf_token` cookie.
   - Send `credentials: 'include'` and the `X-CSRF-Token` header on every mutating `/admin/*` request.
3. **Webhooks (CSRF-Exempt):**
   - `POST /payment/webhook/stripe` verifies the Stripe signature header.
   - `POST /webhooks/resend` verifies the Svix signature header.
   - `POST /webhooks/telegram` verifies the `X-Telegram-Bot-Api-Secret-Token` header against `TELEGRAM_WEBHOOK_SECRET`.

---

## Main Route Groups

| Prefix | Domain | Purpose |
| --- | --- | --- |
| `/auth/*` | `identity` | Buyer login, registration, logout, and OAuth callback |
| `/user/*` | `identity` | Buyer profile and preferences |
| `/items/*` | `catalog` | Public storefront item listing, search, and detail (never returns `min_price`) |
| `/chat/*` | `negotiation` | Real-time AI negotiation chat and SSE stream (`EventSource` with `withCredentials: true`) |
| `/payment/*` | `billing` | Stripe Checkout confirmation, order history, and Stripe webhook |
| `/webhooks/*` | `webhooks` | Inbound webhooks (Resend, Telegram bot) |
| `/admin/*` | `console` + domains | Admin 2FA auth, items, chats, orders, and seller payout (`PATCH /admin/orders/{order_id}/payout`) |
| `/health`, `/ready` | `main.py` | Liveness and readiness probes |
