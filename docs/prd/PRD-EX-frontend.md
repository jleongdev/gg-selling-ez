# PRD: Frontend — Storefront and Admin Dashboard (React / Next.js)

- **Owner:** EX (Frontend Lead)
- **Build Window:** Dec 2 to Dec 4 (Code Freeze: **Dec 4, 23:59**)
- **Related PRDs:** [Terry (Backend Refactor)](PRD-TERRY-backend-refactor.md) · [Jackson (Telegram Bot)](PRD-JACKSON-telegram-bot.md) · [Jerry  (DevOps)](PRD-JERRY-devops.md)

---

## 1. Objective

Build two separate frontend applications as dedicated Vercel projects connected to the FastAPI backend (`http://localhost:8000`):
1. **Frontend Storefront (`frontend/` Vercel project):** Let buyers browse items, negotiate with the AI agent, and pay with Stripe Checkout.
2. **Admin Console (`admin/` Vercel project):** Let admins moderate items and buyers, monitor AI chats, and track seller payouts.

Do not mount the admin dashboard under `/_console` or use a custom subdomain. Deploy it as its own dedicated Vercel project (`ADMIN_URL`).

---

## 2. Backend Integration Rules

1. **API Contract:** Read `http://localhost:8000/docs` or [`docs/api/openapi.json`](../api/openapi.json).
2. **Cookie Authentication (Do Not Install `@supabase/supabase-js`):**
   - FastAPI sets an httpOnly cookie: `nl_sid` for buyers and `admin_sid` for admins.
   - Set `credentials: 'include'` on every API request.
   - Read the CSRF cookie (`nl_csrf` for buyer routes, `csrf_token` for `/admin/*` routes).
   - Send that token in the `X-CSRF-Token` header on every `POST`, `PATCH`, `PUT`, and `DELETE` request.
3. **Realtime Chat (Use SSE, Not Supabase Realtime):**
   - Open `new EventSource(url, { withCredentials: true })` to receive AI replies and typing events.
4. **Dev Server:**
   - Keep `bun dev` working on port `3000` in `frontend/` so `mise run dev` starts the full stack.

---

## 3. Scope

### A. Buyer Storefront (Priority 1)

- **Catalog Page (`/`):**
  - Show active items with photo, title, listing price, condition, and seller name.
  - Add search and a status filter (available or sold).
- **Item Detail Page (`/items/[id]`):**
  - Show the photo gallery, description, condition, price, and a **Negotiate with AI** button.
  - Note: Jackson's Telegram bot sends sellers a direct link to `/items/[id]`.
- **Buyer Login and Register (`/login`, `/register`):**
  - Connect forms to the FastAPI `/auth/*` endpoints.
- **AI Negotiation Chat (`/items/[id]/chat` or drawer):**
  - Send buyer offers to the FastAPI chat endpoint and show live AI replies from SSE.
  - Show the Stripe Checkout button when the AI accepts an offer.
- **Checkout Result Pages (`/checkout/success`, `/checkout/cancel`):**
  - Call the FastAPI payment confirm endpoint on `/checkout/success` and show the order status.

### B. Admin Console (`admin/`, Dedicated Vercel Project, Priority 2)

Deploy the Admin Console as a separate Vercel project (`https://<admin-project>.vercel.app`, `ADMIN_URL`; Infisical `/Admin` folder):
- **Admin Login (`/login`):** Connect email, password, and 2FA OTP to `/admin/auth/*`.
- **Overview and Payouts (`/` and `/orders`):**
  - Show summary counts (`GET /admin/summary`) for users, Telegram sellers, items, orders, pending or paid payouts, and total sales.
  - Show an orders table with status updates (`PUT /admin/orders/{id}/status`), refunds (`POST /admin/orders/refund/{item_id}`), and a **Mark Paid** button (`PATCH /admin/orders/{id}/payout`).
- **Sellers (`/sellers`):** List registered Telegram consignment sellers (`GET /admin/sellers`).
- **Items Moderation (`/items`):** List and delete items (`GET /admin/items`, `DELETE /admin/items/{id}`). Sellers create and edit items through the Telegram bot.
- **Chats Monitoring (`/chats`):** View read-only chat transcripts (`GET /admin/chats`, `GET /admin/chats/{user_id}`) and toggle AI on or off (`GET` / `PUT /admin/users/{user_id}/ai`).
- **Users Moderation (`/users`):** List, ban or unban, and delete buyers (`GET /admin/users`, `PUT /admin/users/{user_id}/ban`, `DELETE /admin/users/{user_id}`).

---

## 4. Milestones (Dec 2 to Dec 4)

| Day | Deliverable | Done Criteria |
| --- | --- | --- |
| **Day 1 (Dec 2)** | New React/Next.js storefront in `frontend/`, API client (cookies + CSRF), Catalog (`/`), and Item Detail (`/items/[id]`) | `mise run dev` starts `:3000` and shows live items from FastAPI |
| **Day 2 (Dec 3)** | Buyer Auth, AI Negotiation Chat (SSE), and Stripe Checkout success/cancel pages | Full buyer flow works from browse to paid order |
| **Day 3 (Dec 4)** | Dedicated `admin/` Vercel project (login, overview, orders/payouts, sellers, items, chats, users) and mobile layout check | **Code Freeze**; all 3 Vercel projects (`frontend`, `backend`, `admin`) deployed with Jerry  |
