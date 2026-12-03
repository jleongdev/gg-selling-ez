# PRD: Telegram Bot and Seller Listing Agent (Inside FastAPI)

- **Owner:** Jackson (Backend — Telegram Bot and Agent)
- **Build Window:** Dec 2 to Dec 4 (Code Freeze: **Dec 4, 23:59**)
- **Related PRDs:** [Terry (Backend Refactor)](PRD-TERRY-backend-refactor.md) · [EX (Frontend)](PRD-EX-frontend.md) · [Jerry  (DevOps)](PRD-JERRY-devops.md)

---

## 1. Objective

Build the Telegram Seller Bot and Listing Agent inside `backend/`.
Let sellers list and manage unused items through Telegram without an app or web dashboard.

---

## 2. Seller Flow

1. **First-Time Onboarding (`/start`):**
   - Greet the seller.
   - Register the seller immediately with `SellerService.upsert_telegram_seller(telegram_id, username, display_name)`.
   - Ask for an optional phone number (for buyer inquiries) with a **Skip** button.
   - Ask for an optional email address (for fallback sale alerts) with a **Skip** button.
2. **Main Menu:**
   - If the seller has 0 items, prompt them to create their first listing.
   - If the seller has 1 or more items, show inline buttons for item CRUD:
     - **Create Listing**
     - **Check Status** (list items with status and storefront link)
     - **Edit Listing** (update title, description, price, or floor price)
     - **Delete Listing** (soft-delete the item)
3. **Create Listing Flow:**
   - Ask the seller to upload 1 to 4 item photos.
   - Download the photos from the Telegram File API.
   - Run `domains/negotiation/image_analyzer.py` to create a 3-language draft (English, Bahasa Melayu, Chinese) with title, description, condition, listing price, and floor price.
   - Send the 3-language draft to the seller with **Approve**, **Edit Price**, and **Cancel** buttons.
   - After approval, call `CatalogService.create_item_for_seller(...)` to upload photos to R2 and publish the item.
   - Send the live storefront URL (`{FRONTEND_URL}/items/{item_id}`) to the seller.
4. **Sale Notifications:**
   - Subscribe a module-level handler to `purchase.fulfilled` on `core/bus.py` in `backend/main.py`.
   - Send a Telegram message to `seller_telegram_id` when an item sells.
   - If the seller saved an email address, also send an email alert with `core/email_service.py`.

---

## 3. Architecture Rules

- **Webhook Route:** Add `POST /webhooks/telegram` in `backend/domains/webhooks/`.
- **Webhook Security:** Verify the `X-Telegram-Bot-Api-Secret-Token` header against `TELEGRAM_WEBHOOK_SECRET`.
- **Chat State (Upstash Redis):** Store Telegram onboarding and draft state with a TTL in Upstash Redis (`UPSTASH_REDIS_REST_URL` and `UPSTASH_REDIS_REST_TOKEN`, or `core/cache.py` via `REDIS_URL`) so Vercel serverless functions stay stateless.
- **Domain Boundaries:**
  - Do not query Supabase tables directly in webhook handlers.
  - Call `SellerService` (`domains/identity`), `CatalogService` (`domains/catalog`), and `image_analyzer` (`domains/negotiation`) through package exports or `console/`.
  - Keep `uv run pytest tests/test_domain_boundaries.py` green.
- **Secrets (injected from Infisical `/Backend` by `mise run dev`):**
  - `TELEGRAM_BOT_TOKEN` (provisioned by Jerry )
  - `TELEGRAM_WEBHOOK_SECRET` (provisioned by Jerry )
  - `UPSTASH_REDIS_REST_URL` and `UPSTASH_REDIS_REST_TOKEN` (already in Infisical `dev /Backend`)
  - `REDIS_URL` (local Redis in `dev`; Upstash `rediss://` in `prod`)

---

## 4. Milestones (Dec 2 to Dec 4)

| Day | Deliverable | Done Criteria |
| --- | --- | --- |
| **Day 1 (Dec 2)** | `POST /webhooks/telegram` with secret check, `/start` onboarding (register + optional phone and email), and Redis state | Bot replies to `/start`, saves seller in DB, and shows the menu |
| **Day 2 (Dec 3)** | Photo upload, 3-language AI draft, seller approval, publish to storefront, and return live URL | Photo sent in Telegram creates a live item on EX's storefront |
| **Day 3 (Dec 4)** | Seller CRUD (status, edit, delete) and `purchase.fulfilled` Telegram + email sale alerts | **Code Freeze**; full seller flow works on Vercel staging |
