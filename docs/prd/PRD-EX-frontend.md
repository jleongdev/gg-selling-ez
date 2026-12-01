# PRD: Frontend — Storefront and Admin Dashboard (React / Next.js)

- **Owner:** EX (Frontend Lead)
- **Build Window:** Dec 2 to Dec 4 (Code Freeze: **Dec 4, 23:59**)
- **Related PRDs:** [Terry (Backend Refactor)](PRD-TERRY-backend-refactor.md) · [Jackson (Telegram Bot)](PRD-JACKSON-telegram-bot.md) · [Jason (DevOps)](PRD-JASON-devops.md)

---

## 1. Objective

Build a new frontend in `frontend/` with a React or Next.js e-commerce template.
Connect the frontend to the FastAPI backend (`http://localhost:8000`).

Deliver two apps in one frontend project:
1. **Buyer Storefront:** Let buyers browse items, negotiate with the AI agent, and pay with Stripe Checkout.
2. **Admin Dashboard (`/_console`):** Let admins manage items, monitor AI chats, and track seller payouts.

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

### B. Admin Dashboard (`/_console`, Priority 2)

- **Admin Login (`/_console/login`):** Connect email, password, and 2FA OTP to `/admin/auth/*`.
- **Overview and Payouts (`/_console`):**
  - Show counts for active items, sold items, and total revenue.
  - Show an orders table with item, buyer, final price, Telegram seller handle, and a **Mark Paid** button (`PATCH /admin/orders/{id}/payout`).
- **Items Page (`/_console/items`):** List, edit, or delete items.
- **Chats Page (`/_console/chats`):** View active AI chats and toggle AI on or off.

---

## 4. Milestones (Dec 2 to Dec 4)

| Day | Deliverable | Done Criteria |
| --- | --- | --- |
| **Day 1 (Dec 2)** | New React/Next.js app in `frontend/`, API client (cookies + CSRF), Catalog (`/`), and Item Detail (`/items/[id]`) | `mise run dev` starts `:3000` and shows live items from FastAPI |
| **Day 2 (Dec 3)** | Buyer Auth, AI Negotiation Chat (SSE), and Stripe Checkout success/cancel pages | Full buyer flow works from browse to paid order |
| **Day 3 (Dec 4)** | Admin Dashboard (`/_console` login, items, orders, payout button, chats) and mobile layout check | **Code Freeze**; deployed on Vercel with Jason |
