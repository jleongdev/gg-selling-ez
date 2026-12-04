# Latest Backend State — Frontend Integration Reference

- **Captured:** 2026-12-04, from the live backend at `http://localhost:8000/openapi.json` (53 paths) and `backend/main.py`.
- **Purpose:** Single reference for what the FastAPI backend currently exposes, so the storefront (`frontend/`) and console (`admin/`) can integrate without re-reading the source.
- **API docs (dev only):** `http://localhost:8000/docs` · `http://localhost:8000/openapi.json` (hidden when `ENV=production`).

---

## Cross-cutting rules the client must honour

- Cookies: httpOnly `nl_sid` (buyer) / `admin_sid` (admin); readable `nl_csrf` (buyer) / `csrf_token` (admin).
- Send `X-CSRF-Token` on `POST`, `PUT`, `PATCH`, `DELETE`, read from the matching CSRF cookie.
- `credentials: 'include'` on every request. Never install `@supabase/supabase-js`.
- CORS already allows `localhost:3000`, `localhost:3001`, and `https://*.vercel.app`; `Retry-After` is exposed for 429 cooldowns.
- IP rate limiting + request-defense middleware are active; expect `429` with `detail.retryAfterSeconds`.
- Turnstile header (`X-Turnstile-Token`) enforced on login/register in production only (dev bypasses it).
- `GET /auth/session` and `GET /admin/auth/session` reissue their CSRF cookies — call on boot.

---

## Buyer storefront

### Catalog — public, no auth

| Endpoint | Notes |
|---|---|
| `GET /items?keyword=` | All items. `keyword` searches descriptions. Status filter is client-side. |
| `GET /items/featured?limit=` | Featured items for a homepage strip. |
| `GET /items/{item_id}` | Item detail. |

Item shape: `item_id` (= `id`), `name`, `description`, `condition`, `price`, `image_path`, `status`, `created_at`, `images` (**JSON string** of CDN URLs — must parse), `translations` (object **or** JSON string: en/ms/zh), optional `seller_display_name` / `seller_username` / `seller_phone`.

- `discounted_price` appears **only** for the signed-in buyer with a negotiated offer.
- `min_price` is never returned on buyer routes.

### Auth

| Endpoint | Notes |
|---|---|
| `POST /auth/login` | Sets httpOnly `nl_sid` + readable `nl_csrf`. `X-Turnstile-Token` required in prod. |
| `POST /auth/register` | Opens **no** session; user must confirm email first. |
| `GET /auth/session` | Boot call; returns `{user}` or 401, and reissues CSRF cookie. |
| `POST /auth/logout` | Needs CSRF header. |
| `POST /auth/password/forgot` | Always `{sent: true}`. |
| `POST /auth/password/reset` | One reset per emailed link. |
| `GET /auth/oauth/start?provider=&next=` | Google OAuth entry. |
| `GET /auth/callback` | Server 302 lander → `/confirm?status=confirmed`, `/reset-password`, or `/login?error=…` — those pages must exist. |

### Account — needs `nl_sid`

`GET /user/{user_id}/account` · `PUT /user/{user_id}/profile` · `PUT /user/{user_id}/language` · `PUT /user/{user_id}/email` · `PUT /user/{user_id}/password` · `DELETE /user/{user_id}` (self-delete).

### AI negotiation chat

| Endpoint | Notes |
|---|---|
| `POST /chat/stream` | **Not** EventSource: AI SDK v1 UI message stream over `multipart/form-data` (`user_id`, `message`, `item_id`, up to 4 image files). Emits `data-discount`, `data-cooldown-warning`, `data-turn-timeout`, `error`; `[[STATUS:…]]` tokens inside text-delta; terminates `data: [DONE]`. |
| `GET /chat/history/{user_id}?limit&offset` | `{messages, has_more, next_offset}`; messages have `role`, `content`, `source` (ai/admin/system/human). |
| `DELETE /chat/history/{user_id}` | Clear conversation. |
| `GET /chat/settings/{user_id}` | `ai_enabled` — show human-takeover state. |
| `GET /chat/unread` | Seed the unread badge. |
| `POST /chat/read` | Stamp conversation read. |
| `POST /chat/typing` | Optional typing ping; throttle it. |
| `GET /chat/notifications/stream` | SSE via `new EventSource(url, {withCredentials: true})`; events `new_message` / `typing`. |

### Payments

| Endpoint | Notes |
|---|---|
| `POST /payment/checkout` `{item_id}` | → `{checkout_url}`; 409 when no longer available. |
| `POST /payment/confirm-payment?item_id&user_id&session_id` | → `success` / `already_sold` / `refunded` / `pending` (webhook delay). |
| `GET /payment/orders/user/{user_id}` | Buyer's orders (checkout-success fallback). |
| `GET /payment/active/{user_id}` | In-flight payments. |
| `GET /payment/transactions` | Transaction history. |

---

## Admin console

| Area | Endpoints |
|---|---|
| Login | `POST /admin/auth/login` (→ `handle`) → `POST /admin/auth/verify-2fa`; `GET /admin/auth/session`; `GET /admin/auth/csrf` (needs session); `POST /admin/auth/logout` |
| Overview | `GET /admin/summary` — 14 counters incl. `orders_*`, `payouts_*`, `sales_total` |
| Orders & payouts | `GET /admin/orders`, `GET /admin/orders/{order_id}`, `PUT /admin/orders/{order_id}/status`, `PATCH /admin/orders/{order_id}/payout` `{status: paid\|pending}`, `POST /admin/orders/refund/{item_id}` (**item id**, not order id) |
| Sellers | `GET /admin/sellers` |
| Items moderation | `GET /admin/items` (**includes `min_price`** — must never leak to the buyer app), `DELETE /admin/items/{item_id}` |
| Chats | `GET /admin/chats`, `GET /admin/chats/{user_id}`, `GET`/`PUT /admin/users/{user_id}/ai` |
| Users | `GET /admin/users`, `PUT /admin/users/{user_id}/ban`, `DELETE /admin/users/{user_id}` |

---

## Not frontend-facing

- `POST /payment/webhook/stripe` — Stripe server-to-server.
- `GET /`, `GET /health`, `GET /ready` — ops probes.

---

## Integration status (as of this capture)

- **Day 1 (done):** catalog + item detail wired to `GET /items`, `GET /items/{item_id}`; API client with cookies + CSRF in `lib/api.ts`.
- **Day 2 (pending):** replace `lib/auth.ts` stub with `POST /auth/login` / `POST /auth/register`; wire chat (`POST /chat/stream`, history, SSE) and checkout pages.
- **Day 3 (pending):** scaffold `admin/` against the admin endpoints above.
