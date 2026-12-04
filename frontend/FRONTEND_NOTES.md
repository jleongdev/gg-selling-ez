# Frontend Approach — Buyer Storefront and Admin Console

- **Owner:** EX (Frontend Lead)
- **Status:** Design notes. No application code yet.
- **Build window:** Dec 2 to Dec 4 (Code Freeze: Dec 4, 23:59).
- **Source PRDs:** [EX](../docs/prd/PRD-EX-frontend.md) · [Terry](../docs/prd/PRD-TERRY-backend-refactor.md) · [Jackson](../docs/prd/PRD-JACKSON-telegram-bot.md) · [Jerry](../docs/prd/PRD-JERRY-devops.md)
- **API contract:** [`docs/api/openapi.json`](../docs/api/openapi.json) and `http://localhost:8000/docs`.

---
## TODO: integrate with backend (auth, items)

## 1. Goal

Build two React applications:
1. **Buyer Storefront** in `frontend/`.
2. **Admin Console** in `admin/`.

Use **Next.js with the App Router**. Next.js is a React framework.
Do **not** mount the Admin Console inside the buyer app.
Deploy both apps as separate Vercel projects.

The buyer app lets a buyer browse items, chat with the AI, and pay with Stripe.
The admin app lets an admin log in with 2FA, moderate data, monitor chats, and mark seller payouts.

### Current repository state

`frontend/` and `admin/` contain placeholder HTML only.
The previous SPA was Nuxt/Vue in git history. Do not copy it.
Use the old SPA only as a behavior reference.
Do not import the generic electronics ecommerce template from the old note.
That template includes its own Node backend and a combined dashboard.
It conflicts with the FastAPI and separate-admin requirements.

---

## 2. Stack and Decisions

| Area | Choice | Reason |
| --- | --- | --- |
| Framework | Next.js App Router (React 19) | React requirement, Vercel support, file routing |
| Language | TypeScript, strict mode | Safer API contracts in a 3-day build |
| Styling | Tailwind CSS | Fast responsive UI work |
| Components | shadcn/ui (Radix primitives) | Accessible dialogs, tables, inputs, toasts |
| Server state | TanStack Query | Loading, error, retry, cache invalidation |
| Chat stream | AI SDK React (`@ai-sdk/react`) | Backend emits the AI SDK v1 UI message stream |
| Notifications | Native `EventSource` | Backend uses SSE with cookie auth |
| Forms | Plain controlled forms + small validators | Avoid extra form libraries |
| Tests | Vitest + Testing Library, Playwright smoke | Matches current mise tasks |
| Package manager | Bun | `mise run dev` and Vercel scripts use Bun |
| Auth client | None | Never install `@supabase/supabase-js` |

### Why two apps, not one

- The PRD requires separate Vercel projects and domains.
- Buyer cookie `nl_sid` and admin cookie `admin_sid` stay isolated.
- The admin bundle never ships in the public storefront.
- A failure in one app does not take down the other.
- Vercel Root Directory is simply `frontend` or `admin`.

### Shared code

Do not create a workspace package at first.
Duplicate a small set of files: API client, CSRF reader, error parser, types, and format helpers.
This avoids Vercel monorepo root and build issues during the hackathon.
Keep the two copies identical where possible.
Create a shared package only if there is spare time after deployment.

---

## 3. System Map

```text
Buyer browser  :3000 ── cookies + CSRF ──> FastAPI :8000
Admin browser  :3001 ── cookies + CSRF ──> FastAPI :8000
Stripe Checkout ── redirect ──> :3000/checkout/success
Telegram bot ── link ──> :3000/items/{item_id}
```

- The API sets `nl_sid` for buyers and `admin_sid` for admins.
- The API sets readable CSRF cookies: `nl_csrf` for buyers and `csrf_token` for admins.
- Every API request uses `credentials: 'include'`.
- Every mutation sends `X-CSRF-Token`.
- Chat and notification channels use SSE.

---

## 4. Buyer App Structure (`frontend/`)

```text
frontend/
├─ app/
│  ├─ layout.tsx                     # Root shell, fonts, providers, header, footer
│  ├─ page.tsx                       # Catalog page (/)
│  ├─ globals.css                    # Tailwind import and design tokens
│  ├─ error.tsx                      # Route error boundary
│  ├─ not-found.tsx                  # 404 page
│  ├─ items/
│  │  ├─ [id]/
│  │  │  ├─ page.tsx                 # Item detail (/items/[id])
│  │  │  └─ chat/page.tsx            # AI negotiation (/items/[id]/chat)
│  ├─ login/page.tsx                 # Buyer login
│  ├─ register/page.tsx              # Buyer registration
│  ├─ confirm/page.tsx               # Email confirmation landing
│  ├─ reset-password/page.tsx        # Password reset from email link
│  └─ checkout/
│     ├─ success/page.tsx            # Stripe return, call confirm-payment
│     └─ cancel/page.tsx             # Stripe cancel message
├─ components/
│  ├─ providers.tsx                  # QueryClient, Auth, Toast providers
│  ├─ layout/site-header.tsx         # Logo, nav, language, account, unread badge
│  ├─ layout/site-footer.tsx         # Footer links and brand note
│  ├─ catalog/catalog-toolbar.tsx    # Search input and status filter
│  ├─ catalog/item-grid.tsx          # Responsive item grid and empty state
│  ├─ catalog/item-card.tsx          # Photo, title, price, condition, seller
│  ├─ item/item-gallery.tsx          # Photo gallery with thumbnails
│  ├─ item/item-detail.tsx           # Description, condition, price, seller
│  ├─ item/seller-badge.tsx          # Seller name and optional contact
│  ├─ chat/chat-view.tsx             # Message list, scroll, load older
│  ├─ chat/chat-message.tsx          # AI, buyer, seller, system message styles
│  ├─ chat/chat-composer.tsx         # Text input, send, typing ping
│  ├─ chat/typing-indicator.tsx      # "Seller is typing" and AI status
│  ├─ chat/cooldown-notice.tsx       # 429 countdown and timeout notice
│  ├─ chat/pay-bar.tsx               # Effective price and checkout button
│  ├─ auth/auth-form.tsx             # Shared login and register form fields
│  ├─ auth/turnstile.tsx             # Cloudflare Turnstile widget
│  ├─ checkout/checkout-result.tsx   # Success, refund, pending, error states
│  └─ ui/                            # shadcn/ui generated primitives
├─ lib/
│  ├─ env.ts                         # Read and validate public env values
│  ├─ api.ts                         # Fetch wrapper: cookies, CSRF, errors
│  ├─ csrf.ts                        # Read nl_csrf cookie
│  ├─ errors.ts                      # Normalize FastAPI error shapes
│  ├─ types.ts                       # Item, Message, Order, User types
│  ├─ items.ts                       # Parse images, translations, price
│  ├─ format.ts                      # MYR, dates, condition labels
│  ├─ auth.tsx                       # AuthProvider, useAuth, route guard
│  ├─ realtime.ts                    # Notification EventSource singleton
│  ├─ chat.ts                        # Chat transport, history mapping, data parts
│  ├─ query-keys.ts                  # Stable TanStack Query keys
│  └─ i18n.ts                        # en/ms/zh selection for item fields
├─ hooks/
│  ├─ use-catalog.ts                 # Catalog query and client-side filter
│  ├─ use-item.ts                    # Item query and price refresh
│  ├─ use-chat.ts                    # Chat session and stream state
│  ├─ use-unread.ts                  # Unread badge and read stamp
│  └─ use-checkout.ts                # Checkout start and redirect
├─ public/                           # Static images and icons
├─ e2e/buyer.spec.ts                 # Buyer smoke tests
├─ next.config.ts                    # Optional API rewrite, image config
├─ tsconfig.json                     # TypeScript strict configuration
├─ package.json                      # Scripts: dev, build, lint, typecheck, test
├─ .env.example                      # Public env template
└─ vitest.config.ts                  # Unit test configuration
```

### Buyer page responsibilities

| File | Responsibility |
| --- | --- |
| `app/layout.tsx` | Render the global shell. Wrap pages in providers. Show header and footer. |
| `app/page.tsx` | Show active and sold items. Provide search and status filter. |
| `app/items/[id]/page.tsx` | Show gallery, description, condition, price, and seller. Link to chat. |
| `app/items/[id]/chat/page.tsx` | Render the negotiation chat for the current buyer. |
| `app/login/page.tsx` | Log in with email and password. Redirect to `next` or `/`. Handle `?error=` states from the OAuth callback. |
| `app/register/page.tsx` | Create an account. Show "check your email" after success. |
| `app/confirm/page.tsx` | Landing for signup confirmation links. Show the result. Then redirect to `/`. |
| `app/reset-password/page.tsx` | Landing for recovery links. Take a new password. Then redirect to login. |
| `app/checkout/success/page.tsx` | Confirm payment with Stripe session data. Show order result. |
| `app/checkout/cancel/page.tsx` | Explain that payment was cancelled. Link back to the item. |
| `app/error.tsx` | Show a friendly error and a retry action. |
| `app/not-found.tsx` | Show a 404 page with a link to the catalog. |

### Key buyer library files

| File | Responsibility |
| --- | --- |
| `lib/env.ts` | Read `NEXT_PUBLIC_API_URL` and `NEXT_PUBLIC_TURNSTILE_SITE_KEY`. Fail fast in production. |
| `lib/api.ts` | One fetch wrapper. Add credentials, CSRF header, JSON handling, and 401 redirect. |
| `lib/csrf.ts` | Read and decode the `nl_csrf` cookie. Return an empty string on the server. |
| `lib/errors.ts` | Convert FastAPI `detail` values into a readable message. Handle `detail` objects. |
| `lib/types.ts` | Define `Item`, `ItemTranslation`, `ChatMessage`, `Order`, `SessionUser`, and SSE events. |
| `lib/items.ts` | Parse `images` from a JSON string. Resolve localized fields. Compute effective price. |
| `lib/format.ts` | Format MYR, dates, and condition text. |
| `lib/auth.tsx` | Own the session state. Boot with `GET /auth/session`. Provide a route guard. |
| `lib/realtime.ts` | Open one notification stream per session. Reconnect with backoff. Dispatch typed events. |
| `lib/chat.ts` | Configure the AI SDK transport. Map history to UI messages. Handle data parts. |
| `lib/query-keys.ts` | Keep query keys stable for cache invalidation. |
| `lib/i18n.ts` | Select `translations[locale]` with a fallback to the top-level item fields. |

---

## 5. Admin App Structure (`admin/`)
See ADMIN_NOTES.md 

## 6. Buyer Pages and API Calls

| Page | API calls | Notes |
| --- | --- | --- |
| `/` | `GET /items`, optional `GET /items/featured` | `keyword` searches descriptions. Filter status on the client. |
| `/items/[id]` | `GET /items/{item_id}` | Show seller attribution when present. Hide `min_price`. |
| `/items/[id]/chat` | See chat table below | One conversation per buyer. `item_id` is context only. |
| `/login` | `POST /auth/login`, `GET /auth/session` | Turnstile header in production. Handle `?error=` from the OAuth callback. |
| `/register` | `POST /auth/register` | No session is opened. Show confirmation message. |
| `/confirm` | `GET /auth/session` | Supabase confirmation links land here. The callback opens the session. |
| `/reset-password` | `POST /auth/password/forgot`, `POST /auth/password/reset` | Recovery links land here. One reset per link. Needs CSRF. |
| `/checkout/success` | `POST /payment/confirm-payment`, `GET /payment/orders/user/{user_id}` | Confirm with Stripe `session_id`. Poll orders as fallback. |
| `/checkout/cancel` | None | Link back to the item. |

### Chat page calls

| Endpoint | Use |
| --- | --- |
| `GET /items/{item_id}` | Show the item summary and current effective price. |
| `GET /chat/history/{user_id}?limit=20&offset=0` | Load recent messages. Load older pages. |
| `POST /chat/stream` | Send a message and receive the AI stream. |
| `GET /chat/settings/{user_id}` | Read `ai_enabled`. Show the human takeover state. |
| `GET /chat/unread` | Seed the header badge. |
| `POST /chat/read` | Stamp the conversation as read. |
| `POST /chat/typing` | Optional typing ping. Throttle it. |
| `GET /chat/notifications/stream` | Receive live messages and typing events. |
| `POST /payment/checkout` | Start Stripe Checkout for the item. |

### Item response details

- `item_id` is an alias of `id`. Use `item_id` in the UI.
- `images` is a **JSON string** that contains an array of CDN URLs. Parse it.
- `image_path` is also a string. Treat it as internal.
- `translations` may be an object or a JSON string. Read both shapes.
- `seller_display_name`, `seller_username`, and `seller_phone` are optional.
- Show a safe fallback seller name. Do not show the phone by default.
- `discounted_price` appears only for a signed-in buyer with a negotiated offer.
- Show `discounted_price ?? price` as the current price.
- Never expect `min_price` in a response. Never request it.
- Scope cached item responses to the signed-in user. `discounted_price` is buyer-private.
  Clear the item cache when the user signs in, signs out, or changes.
  Patch the cached entry when `data-discount` arrives. Do not refetch the full item for it.
- Show a placeholder when an item has no image.

---

## 7. Admin Pages and API Calls
See ADMIN_NOTES.md

## 8. API Client Rules

### Base URL and cookies

- Set `NEXT_PUBLIC_API_URL` to the FastAPI origin.
- Use `credentials: 'include'` on every request.
- Never install Supabase client code.
- Never store a session token in `localStorage` or `sessionStorage`.

### CSRF

- Buyer cookie name: `nl_csrf`.
- Admin cookie name: `csrf_token`.
- Read the cookie in the browser. Decode it with `decodeURIComponent`.
- Send the value in `X-CSRF-Token` on `POST`, `PUT`, `PATCH`, and `DELETE`.
- Do not send it on `GET`, `HEAD`, or `OPTIONS`.
- `GET /auth/session` reissues the buyer CSRF cookie. Call it on boot.
- `GET /admin/auth/session` reissues the admin CSRF cookie. Call it on boot.
- `GET /admin/auth/csrf` requires an admin session. Use it only after login, not to bootstrap.
- After admin login, call `GET /admin/auth/session` before the first mutation.

### Error handling

FastAPI returns errors in several shapes:
- `detail` is a string.
- `detail` is an object, such as the chat cooldown payload.
- `detail` is a list of validation errors.

The API client must convert all shapes into a readable message.
Handle these status codes:
- `401`: session is gone. Clear local user state. Redirect to login.
- `403`: CSRF failure or banned account. Show the message. Clear session on ban.
- `409`: item is no longer available. Refresh the item.
- `429`: rate limit. Show a countdown. Read `Retry-After` and `detail.retryAfterSeconds`.
- `5xx`: show a generic error. Do not show backend internals.

### Turnstile

- Load the Turnstile widget on buyer login, buyer register, and admin login.
- Send the token in `X-Turnstile-Token`.
- Development mode bypasses Turnstile.
- Production needs `NEXT_PUBLIC_TURNSTILE_SITE_KEY` and backend `TURNSTILE_HOSTNAMES`.
- Read `NEXT_PUBLIC_TURNSTILE_SITE_KEY` from env. Hide the widget when the key is empty.

---

## 9. Authentication Flows

### Buyer

1. On app boot, call `GET /auth/session`.
2. `200` returns `{ user }`. Store it in `AuthProvider`.
3. `401` means anonymous. Do not treat it as an error.
4. Login calls `POST /auth/login` with `{ email, password }`.
5. Register calls `POST /auth/register` with `{ email, password }`.
6. Registration does not open a session. Show "check your email".
7. After login, call `GET /auth/session` again. Redirect to `next` or `/`.
8. Logout calls `POST /auth/logout` with CSRF.
9. The chat page requires a buyer session. Redirect to `/login?next=...`.
10. Checkout return also requires a session. Show a login prompt when missing.
11. Add a "Sign in with Google" link to `GET /auth/oauth/start` only if time allows.
    The API owns the PKCE flow and `GET /auth/callback`.
    Do not handle tokens in the app. The callback is a browser 302.

### Email link landings

Supabase emails land on pages the buyer app must serve:

- Signup confirmation: `GET /auth/callback` 302s to `/confirm?status=confirmed`.
- Recovery: `GET /auth/callback` 302s to `/reset-password` with a recovery session.
  `POST /auth/password/reset` needs that session plus CSRF.
  A normal login session gets `403` on reset. One reset per link.
- Bad or expired links: the callback 302s to `/login?error=...` or `/login?error=link_invalid`.
  Render a readable message. Link back to forgot-password.
- Email change: the callback 302s to `/profile?status=email_updated`.
  No profile page is planned. Redirect that query to `/` with a toast.
- `POST /auth/password/forgot` always returns `{ sent: true }`. Never reveal whether the email exists.

### Admin

1. Step 1 calls `POST /admin/auth/login` with `{ email, password }`.
2. The response contains a short-lived `handle`.
3. Step 2 calls `POST /admin/auth/verify-2fa` with `{ handle, code }`.
4. Success sets `admin_sid` and `csrf_token`.
5. Call `GET /admin/auth/session` to confirm the session.
6. The console layout checks the session on mount.
7. `401` redirects to `/login?next=...`.
8. Logout calls `POST /admin/auth/logout` with CSRF.
9. Admin and buyer sessions can coexist in one browser.
10. Never reuse the buyer CSRF cookie or session cookie for admin calls.

### Redirect safety

- Accept only same-site paths in `next`.
- Reject absolute URLs and protocol-relative URLs.
- Default to `/` on an invalid value.

---

## 10. Realtime Design

### Notification stream

- Open `GET /chat/notifications/stream` with `new EventSource(url, { withCredentials: true })`.
- Use one connection per browser session. Do not open one per component.
- The stream sends `event: message` frames.
- Message events:
  - `{ "type": "new_message", "message": "...", "role": "ai", "source": "ai", "notify": true }`
  - `{ "type": "typing", "role": "customer" }`
- `source` values: `ai`, `admin`, `system`, `human`.
- The stream echoes the buyer's own message with `source: "human"`.
- Deduplicate the echo against the message just sent.
- Show a toast or badge only when `notify` is true.
- Reconnect with backoff. Check stream liveness every 15 seconds.
- Close the stream on logout.
- Admin chat monitoring has no SSE route. Poll `GET /admin/chats` every 10 to 15 seconds while visible.

### Chat stream

- The backend speaks the AI SDK v1 UI message stream.
- Use `useChat` with `DefaultChatTransport`.
- Point the transport to `POST /chat/stream`.
- Send `{ user_id, message, item_id, language }` as JSON.
- The endpoint also accepts `multipart/form-data` with up to 4 image files.
  Add file upload only if time allows. The JSON path is enough for the PRD.
- Send `credentials: 'include'` and `X-CSRF-Token`.
- Handle these data parts:
  - `data-discount`: update the effective price and pay bar.
  - `data-cooldown-warning`: show a "slow down" notice.
  - `data-turn-timeout`: show a retry action.
  - `data-provider`: optional. Shows which LLM served the turn. Safe to ignore.
- Handle the `error` frame: `{ "type": "error", "errorText": "..." }`. Show a retry action.
- The stream ends with a `data: [DONE]` frame. The AI SDK consumes it for you.
- `[[STATUS:...]]` is an internal progress token inside `text-delta` frames. Do not render it as text.
- Use it as the "AI is working" label.
- With `ai_enabled` false, the stream emits `start` then `finish` with no reply.
  Do not show a pending AI reply. Show the "seller joined" state instead.
- On stream finish, refetch the item and chat settings.
- A `429` ends the turn immediately. Show a countdown from `Retry-After`.
- The AI SDK version must match the stream protocol. Pin it and test on Day 2.

### Chat history

- `GET /chat/history/{user_id}` returns `{ messages, has_more, next_offset }`.
- Each message has `role`, `content`, and `source`.
- Messages have no id and no timestamp. Use a stable local key from index and content.
- Render `source: "admin"` as the seller. Render `source: "system"` as a centered separator.
- Load older messages with the returned `next_offset`.
- One buyer has one conversation. Do not create a new thread per item.
- `item_id` only sets the context for the agent and the item card.

### Unread state

- Seed the badge with `GET /chat/unread`.
- Call `POST /chat/read` when the buyer opens the chat.
- Call it again after new AI or seller messages while the chat is visible.
- Clear the local badge only after the read request succeeds.

---

## 11. Checkout Flow

1. The buyer opens the chat for an item.
2. The item response may include `discounted_price`.
3. The AI stream may emit `data-discount`.
4. Show the current price in the pay bar.
5. The pay button calls `POST /payment/checkout` with `{ item_id }`.
6. The response contains `checkout_url`.
7. Redirect the browser to `checkout_url`.
8. Stripe returns to `/checkout/success?item_id=...&session_id=...`.
9. Call `POST /payment/confirm-payment?item_id=...&session_id=...`.
10. Show one of these outcomes:
    - `success`: purchase confirmed. Show the order id.
    - `already_sold`: webhook already fulfilled it. Show success.
    - `refunded`: another buyer won. Show the refund state.
    - `pending`: webhook is delayed. Show a waiting state and retry.
11. If `session_id` is missing, poll `GET /payment/orders/user/{user_id}`.
12. `/checkout/cancel` shows a simple message and a link back to the item.

The pay bar is the primary checkout path.
It avoids parsing links from AI text.
Optional: detect a Stripe link in the AI message and render a pay card.
Do not trust an arbitrary link. Allow only `https://checkout.stripe.com` hosts.

---

## 12. How to Enable the Buyer and Admin Domains

### 12.1 Local development

| Service | URL | Task |
| --- | --- | --- |
| Buyer app | `http://localhost:3000` | `mise run dev:frontend` |
| Admin app | `http://localhost:3001` | New `mise run dev:admin` |
| FastAPI | `http://localhost:8000` | `mise run dev:backend` |

Steps:
1. Add a `dev:admin` task in `mise.toml`.
2. Set its directory to `admin`.
3. Run it with Infisical `/Admin` and `bun dev --port 3001`.
4. Add `dev:admin` to `dev:all`.
5. Set backend `FRONTEND_URL=http://localhost:3000`.
6. Set backend `ADMIN_URL=http://localhost:3001`.
7. Keep `NEXT_PUBLIC_API_URL=http://localhost:8000` in both apps.

Local cookies work because all services use host `localhost`.
Browsers share cookies across ports on the same host.
The buyer app can read `nl_csrf`.
The admin app can read `csrf_token`.

### 12.2 Vercel default domains (PRD baseline)

Create three Vercel projects:

| Project | Root | Example domain | Main env |
| --- | --- | --- | --- |
| Buyer | `frontend` | `buyer.vercel.app` | `NEXT_PUBLIC_API_URL=https://api.vercel.app` |
| Admin | `admin` | `admin.vercel.app` | `NEXT_PUBLIC_API_URL=https://api.vercel.app` |
| Backend | `backend` | `api.vercel.app` | `FRONTEND_URL`, `ADMIN_URL`, cookie flags |

Backend settings:
- `FRONTEND_URL=https://buyer.vercel.app`
- `ADMIN_URL=https://admin.vercel.app`
- `USER_COOKIE_SECURE=true`
- `ADMIN_COOKIE_SECURE=true`
- `CSRF_COOKIE_SECURE=true`
- `USER_COOKIE_SAMESITE=lax`
- `ADMIN_COOKIE_SAMESITE=lax`
- `CSRF_COOKIE_SAMESITE=lax`

CORS:
- The backend already allows `FRONTEND_URL`, `ADMIN_URL`, and `*.vercel.app`.
- Add any custom origin to `CORS_ORIGINS`.

### 12.3 Cookie-domain problem on `*.vercel.app`

This is the main production risk.
The API sets cookies on the API host.
The buyer and admin apps are different hosts.
The CSRF cookie must be readable by the app JavaScript.
On `*.vercel.app`, browsers treat each subdomain as a separate site.
A cookie set by `api.vercel.app` cannot be set for all of `vercel.app`.
`vercel.app` is a public suffix.
Safari also blocks many third-party cookies.

Result: direct cross-origin calls may fail to read the CSRF cookie.
They may also drop the session cookie in Safari.
Test this on Day 1. Do not wait for deployment day.

### 12.4 Recommended: one registrable domain

Use one parent domain for all three apps:

```text
https://shop.example.com     # buyer
https://admin.example.com    # admin
https://api.example.com      # FastAPI
```

Set these backend values:
- `FRONTEND_URL=https://shop.example.com`
- `ADMIN_URL=https://admin.example.com`
- `API_BASE_URL=https://api.example.com`
- `USER_COOKIE_DOMAIN=.example.com`
- `ADMIN_COOKIE_DOMAIN=.example.com`
- `CSRF_COOKIE_DOMAIN=.example.com`
- `USER_COOKIE_SECURE=true`
- `ADMIN_COOKIE_SECURE=true`
- `CSRF_COOKIE_SECURE=true`

This matches ADR-0005.
It makes the CSRF cookie readable by both apps.
It shares the session cookies across the parent domain.
Add the custom domains in Vercel.
Add them to `CORS_ORIGINS` if they are not in `FRONTEND_URL` or `ADMIN_URL`.

### 12.5 Fallback: same-origin API proxy

Use this only if custom domains are not possible.
Add a Next.js rewrite in both apps:
- Buyer: `/api/:path*` to `${API_PROXY_TARGET}/:path*`.
- Admin: `/api/:path*` to `${API_PROXY_TARGET}/:path*`.
- Set `NEXT_PUBLIC_API_URL=/api`.
- Keep the backend URL in a server-only `API_PROXY_TARGET`.

Effects:
- Browser calls the app origin. Cookies become first-party.
- The app can read the CSRF cookie.
- Next middleware can read the session cookie.
- CORS is no longer needed for the browser.

Requirements:
- Forward cookies and `Set-Cookie`.
- Do not buffer SSE. Test chat and notification streams early.
- Use the proxy for all API traffic. Do not mix proxy auth with direct API calls.
- Increase the proxy timeout for long chat turns.

If SSE fails through the proxy, use custom domains instead.
Do not split auth and SSE across different origins.

### 12.6 Route guards and domains

- Buyer guard covers `/items/[id]/chat` and `/checkout/success`.
- Admin guard covers every route in `(console)`.
- Login pages redirect to the home page when a session exists.
- Use `next` for return paths. Validate it as a same-site path.
- Set `robots: noindex` on every admin page.
- Set a useful title and description on buyer pages.
- Do not use Next middleware for auth unless the API is proxied.
- The cookie belongs to the API origin. The app cannot read it otherwise.

---

## 13. UI and UX Notes

### Buyer

- Mobile-first layout. One column on small screens. Three to four columns on desktop.
- Sticky header with search, language, account, and unread badge.
- Item cards show photo, localized title, price, condition, and seller.
- Sold items are visible but clearly marked. Disable negotiation.
- Chat composer stays above the mobile keyboard. Use safe-area padding.
- Auto-scroll only when the buyer is near the bottom.
- Show optimistic buyer messages. Reconcile with the SSE echo.
- Show AI status text while tools run.
- Show a clear "seller joined" state when `ai_enabled` is false.
- Show a retry action for errors and timeouts.
- Use `aria-live` for new messages. Keep focus in the composer.

### Admin

- Dense desktop layout. Table-first.
- Sidebar with Overview, Orders, Sellers, Items, Chats, Users.
- Show loading skeletons and empty states.
- Confirm every destructive action: delete, refund, ban.
- Disable buttons while a mutation runs.
- Show a toast on success and failure.
- Keep filters and pagination in the URL when easy.
- Poll chats only while the tab is visible.
- Show an "AI off" badge on conversations under human control.

---

## 14. Implementation Order

### Day 1 — Foundation and catalog

1. Scaffold `frontend/` with Next.js, TypeScript, Tailwind, and shadcn/ui.
2. Build `lib/api.ts`, `lib/csrf.ts`, `lib/errors.ts`, and `lib/types.ts`.
3. Build the catalog page, search, status filter, item card, and item detail.
4. Verify live items from FastAPI on `:3000`.
5. Add `dev:admin` and the admin app shell if time allows.
6. Test cookie and CSRF behavior in Chrome and Safari.

### Day 2 — Buyer auth, chat, and checkout

1. Add buyer login and register.
2. Add the auth provider and route guard.
3. Add the chat page, history load, and AI SDK transport.
4. Add the notification stream, unread badge, and read stamp.
5. Add the pay bar and Stripe checkout start.
6. Add checkout success and cancel pages.
7. Run the full buyer flow: browse, log in, negotiate, pay, confirm.

### Day 3 — Admin console and deployment

1. Build admin login with 2FA.
2. Build the console shell and session guard.
3. Build Overview, Orders, Sellers, Items, Chats, and Users.
4. Add payout, refund, ban, and AI toggle actions.
5. Run the mobile layout check.
6. Deploy all three Vercel projects with Jerry.
7. Verify cookies, CORS, SSE, Stripe redirect, and Telegram links.

---

## 15. Tests and Quality Gates

### Unit tests

- CSRF cookie reader.
- API error normalization for string, object, and list `detail`.
- Item parser for `images` JSON string.
- Localized field fallback.
- Effective price selection.
- Chat data-part reducer.
- Order status and payout labels.

### Component tests

- Item card and sold state.
- Pay bar price and disabled state.
- Login and register validation.
- Admin order row actions.
- Confirm dialog behavior.

### End-to-end smoke tests

Buyer:
1. Open catalog.
2. Search for an item.
3. Open item detail.
4. Log in.
5. Send a chat message.
6. See a streamed reply.
7. Start checkout.

Admin:
1. Log in with 2FA in development.
2. See summary counts.
3. Update an order status.
4. Mark a payout.
5. Open a chat transcript.
6. Toggle AI.
7. Ban and unban a test user.

### Commands

Update mise tasks to cover both apps:
- `bun run lint`
- `bun run typecheck`
- `bun run test`
- `bun run build`
- `bun run dev`

Change `build:frontend` from `bun run generate` to `bun run build`.
Add `build:admin`.
Add `test:admin` and `lint:admin` if separate tasks are clearer.

---

## 16. Risks and Mitigations

| Risk | Impact | Mitigation |
| --- | --- | --- |
| CSRF cookie is not readable across `*.vercel.app` | Login works but mutations fail | Use one parent domain or the same-origin proxy |
| Safari blocks third-party cookies | Session is lost on iPhone | Use first-party cookies through a proxy or parent domain |
| SSE is buffered by the proxy | Chat appears frozen | Test early. Disable buffering. Use custom domains if needed |
| AI SDK version mismatch | Chat stream does not render | Pin the version. Keep a small parser fallback |
| `images` is a JSON string | Broken images | Parse it in one helper only |
| Chat history has no ids or timestamps | React key warnings | Build stable local keys |
| Turnstile is not configured in production | Login and register fail | Set site key and hostnames before deploy |
| Stripe redirect uses the wrong frontend URL | Checkout return 404 | Set `FRONTEND_URL` correctly |
| Admin and buyer cookies clash | Random logouts | Keep separate cookie names and scopes |
| Item status filter is not in the API | Incomplete filter | Filter the loaded list on the client |
| Chat is public | Abuse and cost | Require login before chat |
| Floor price leaks | Lost margin | Never request or render `min_price` |

---

## 17. Out of Scope

- Seller web dashboard. Sellers use Telegram only.
- Item create and edit in the admin app. Sellers use Telegram.
- Supabase JS and Supabase Realtime.
- Push notifications and service workers.
- Native mobile app.
- Multi-currency support.
- Full UI translation. English UI first, with item translations optional.
- Advanced analytics dashboards.
- Saved searches, favorites, and recommendations.
- Admin role management.

---

## 18. Open Decisions

1. **Domain strategy:** parent domain or same-origin proxy. This changes deployment.
2. **Chat layout:** dedicated page or drawer. This plan uses a dedicated page.
3. **Chat transport:** AI SDK or a small parser. This plan uses the AI SDK first.
4. **Admin chat freshness:** polling every 10 to 15 seconds. Confirm the interval.
5. **Buyer extra pages:** profile and orders. The PRD does not require them.
   `/confirm` and `/reset-password` are required. Supabase email links land there.
6. **Language switcher:** item fields only or full UI translation.
7. **Image rendering:** plain `<img>` or `next/image` with a CDN remote pattern.

Confirm decisions 1 and 3 before Day 2 because they affect the full data layer.
