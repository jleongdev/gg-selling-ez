## 5. Admin App Structure (`admin/`)

```text
admin/
├─ app/
│  ├─ layout.tsx                     # Root shell, fonts, providers
│  ├─ globals.css                    # Tailwind import and admin tokens
│  ├─ login/page.tsx                 # Email/password then OTP
│  └─ (console)/
│     ├─ layout.tsx                  # Auth guard, sidebar, header
│     ├─ page.tsx                    # Overview (/)
│     ├─ orders/page.tsx             # Orders and payouts
│     ├─ sellers/page.tsx            # Telegram sellers
│     ├─ items/page.tsx              # Item moderation
│     ├─ chats/page.tsx              # Conversation list
│     ├─ chats/[userId]/page.tsx     # Read-only transcript
│     └─ users/page.tsx              # Buyer moderation
├─ components/
│  ├─ providers.tsx                  # QueryClient, AdminAuth, Toast providers
│  ├─ admin-shell.tsx                # Sidebar, top bar, logout, active route
│  ├─ auth/admin-login-form.tsx      # Step 1: email and password
│  ├─ auth/otp-form.tsx              # Step 2: six-digit OTP
│  ├─ dashboard/stat-card.tsx        # Summary metric card
│  ├─ orders/order-table.tsx         # Orders table with actions
│  ├─ orders/status-select.tsx       # Order status update control
│  ├─ orders/payout-button.tsx       # Mark seller payout as paid
│  ├─ orders/refund-button.tsx       # Refund with confirmation
│  ├─ items/item-table.tsx           # Item list and soft delete
│  ├─ sellers/seller-table.tsx       # Seller list
│  ├─ users/user-table.tsx           # User list, ban, unban, delete
│  ├─ chats/chat-list.tsx            # Conversation summaries
│  ├─ chats/chat-transcript.tsx      # Read-only message transcript
│  ├─ chats/ai-toggle.tsx            # Enable or disable AI for a user
│  ├─ shared/data-table.tsx          # Table shell, empty and loading states
│  ├─ shared/status-badge.tsx        # Order, payout, and ban badges
│  ├─ shared/confirm-dialog.tsx      # Destructive action confirmation
│  └─ ui/                            # shadcn/ui generated primitives
├─ lib/
│  ├─ env.ts                         # Read and validate public env values
│  ├─ api.ts                         # Admin fetch wrapper under /admin
│  ├─ csrf.ts                        # Read csrf_token, refresh via /admin/auth/csrf
│  ├─ errors.ts                      # Normalize FastAPI error shapes
│  ├─ types.ts                       # Admin summary, order, seller, user, chat types
│  ├─ auth.tsx                       # Admin session guard and login state
│  ├─ format.ts                      # MYR, dates, labels
│  └─ query-keys.ts                  # Stable TanStack Query keys
├─ e2e/admin.spec.ts                 # Admin smoke tests
├─ next.config.ts                    # Optional API rewrite
├─ tsconfig.json                     # TypeScript strict configuration
├─ package.json                      # Scripts: dev, build, lint, typecheck, test
├─ .env.example                      # Public env template
└─ vitest.config.ts                  # Unit test configuration
```

### Admin page responsibilities

| File | Responsibility |
| --- | --- |
| `app/login/page.tsx` | Run the two-step login. Hide the console layout. Set `noindex`. |
| `app/(console)/layout.tsx` | Check `/admin/auth/session`. Render sidebar only for valid admins. |
| `app/(console)/page.tsx` | Show summary counts and payout status from `/admin/summary`. |
| `app/(console)/orders/page.tsx` | Show orders. Update status, refund, and mark payout. |
| `app/(console)/sellers/page.tsx` | Show Telegram consignment sellers. Read only. |
| `app/(console)/items/page.tsx` | Show live and sold items. Soft delete an item. |
| `app/(console)/chats/page.tsx` | Show conversations. Poll while the tab is visible. |
| `app/(console)/chats/[userId]/page.tsx` | Show a read-only transcript. Toggle AI. |
| `app/(console)/users/page.tsx` | Show buyers. Ban, unban, or delete. |

### Why the admin guard is client-side

The `admin_sid` cookie belongs to the API host.
The Next.js app cannot read it in middleware or a server component.
The guard must call `GET /admin/auth/session` from the browser.
If the API is proxied through the admin app, the cookie becomes first-party.
The guard can then run in middleware. See section 12.

---


## 7. Admin Pages and API Calls

| Page | API calls | Actions |
| --- | --- | --- |
| `/login` | `POST /admin/auth/login`, `POST /admin/auth/verify-2fa`, `GET /admin/auth/session` | Two-step login. |
| `/` | `GET /admin/summary` | Show users, sellers, conversations, items, orders, payouts, sales. |
| `/orders` | `GET /admin/orders`, `PUT /admin/orders/{id}/status`, `POST /admin/orders/refund/{item_id}`, `PATCH /admin/orders/{id}/payout` | Update status. Refund. Mark payout. |
| `/sellers` | `GET /admin/sellers` | Read-only table. |
| `/items` | `GET /admin/items`, `DELETE /admin/items/{id}` | Soft delete with confirmation. |
| `/chats` | `GET /admin/chats` | Conversation list. Poll while visible. |
| `/chats/[userId]` | `GET /admin/chats/{user_id}?limit=10&offset=0` | Read-only transcript. |
| `/chats/[userId]` | `GET /admin/users/{user_id}/ai`, `PUT /admin/users/{user_id}/ai` | Toggle AI takeover. |
| `/users` | `GET /admin/users`, `PUT /admin/users/{user_id}/ban`, `DELETE /admin/users/{user_id}` | Ban, unban, delete. |

### Admin response details

- `GET /admin/summary` returns counts and totals. Render them as cards.
- `GET /admin/orders` returns full order rows plus `buyer_email`.
- Order status values: `pending_info`, `confirmed`, `shipped`, `delivered`, `cancelled`, `refunded`.
- Payout body is `{ "status": "paid" }` or `{ "status": "pending" }`.
- Refund uses the **item id**, not the order id.
- `GET /admin/items` returns `image_path` with resolved URLs.
- `GET /admin/users` returns `id`, `email`, `display_name`, `avatar_url`, `is_banned`, `ai_enabled`, `created_at`.
- `GET /admin/chats` returns summary rows with `last_message`, `last_role`, `message_count`, and `ai_enabled`.
- `GET /admin/chats/{user_id}` returns `{ user_id, messages }`. Messages have `role`, `content`, and `source`.
- The backend rejects self-ban and admin-ban. Show the API error.

---
