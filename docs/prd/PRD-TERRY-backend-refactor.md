# PRD: Backend Refactor — Multi-Seller Telegram Consignment Model

- **Owner:** Terry (Project Manager and Backend Lead)
- **Build Window:** Dec 2 to Dec 4 (Code Freeze: **Dec 4, 23:59**)
- **Live Selling Window:** Dec 5 to Dec 7 (Hackathon Due: **Dec 7**)
- **Related PRDs:** [EX (Frontend)](PRD-EX-frontend.md) · [Jackson (Telegram Bot)](PRD-JACKSON-telegram-bot.md) · [Jerry  (DevOps)](PRD-JERRY-devops.md)

---

## 1. Objective

Change the FastAPI backend from a single-seller store to a managed consignment marketplace.
Telegram users act as sellers.
The platform keeps the current Stripe Checkout escrow (`domains/billing`) and AI negotiation agent (`domains/negotiation`).

This refactor lets:
- **Jackson** connect the Telegram bot to clean seller and item service methods in `backend/`.
- **EX** show seller information on the storefront and track seller payouts in the Admin Dashboard.

---

## 2. Architecture and Domain Boundaries

Keep `backend/tests/test_domain_boundaries.py` green at all times.
Follow the layer order: `identity < catalog < billing < negotiation`.
Use `console/` for multi-domain screens and `core/bus.py` for upward events.

### A. Database Migration (`supabase/migrations/`)

Create one append-only migration file: `YYYYMMDDHHMMSS_add_telegram_sellers.sql`.

1. **Create the `telegram_sellers` table** (owned by `identity`):
   - `telegram_id` (`BIGINT PRIMARY KEY`)
   - `username` (`TEXT`)
   - `display_name` (`TEXT`)
   - `phone` (`TEXT NULL` — optional, for buyer inquiries)
   - `email` (`TEXT NULL` — optional, for fallback sale alerts)
   - `duitnow_id` (`TEXT NULL` — optional, for consignment payout)
   - `created_at`, `updated_at` (`TIMESTAMPTZ DEFAULT now()`)
2. **Update the `items` table** (owned by `catalog`):
   - Add `seller_telegram_id` (`BIGINT NULL REFERENCES telegram_sellers(telegram_id)`).
   - Keep this column nullable so legacy admin items still work.
3. **Update the `orders` table** (owned by `billing`):
   - Add `seller_payout_status` (`TEXT NOT NULL DEFAULT 'pending'` with values `'pending'` or `'paid'`).
   - Add `seller_paid_at` (`TIMESTAMPTZ NULL`).
4. **Update the boundary test:**
   - Add `"telegram_sellers": "identity"` to `TABLE_OWNER` in `backend/tests/test_domain_boundaries.py`.

### B. Service Layer Refactor

1. **`domains/identity`:**
   - Add `SellerService` with `upsert_telegram_seller`, `get_telegram_seller`, and `update_seller_contact`.
   - Do not let other domains query `telegram_sellers` directly.
2. **`domains/catalog`:**
   - Add seller-scoped methods to `CatalogService`:
     - `create_item_for_seller(seller_telegram_id, payload, images)` — upload images to R2 and create the item.
     - `list_items_by_seller(seller_telegram_id)` — return all active items for that seller.
     - `update_item_for_seller(seller_telegram_id, item_id, payload)` — check ownership before the update.
     - `delete_item_for_seller(seller_telegram_id, item_id)` — check ownership before the soft delete.
   - Return safe seller fields (`seller_display_name`, optional `seller_phone`) in public item responses.
   - Never return `min_price` to clients.
3. **`domains/billing` and `console/`:**
   - Keep Stripe Checkout as the escrow payment flow.
   - Add `PATCH /admin/orders/{order_id}/payout` to set `seller_payout_status` to `'paid'`.
   - Include `item_id`, `order_id`, `amount`, and `seller_telegram_id` in the `purchase.fulfilled` bus event.

### C. OpenAPI Contract

Run `mise run docs:openapi` after every route change.
Verify that `docs/api/openapi.json` and `http://localhost:8000/docs` stay current for EX.

---

## 3. Milestones (Dec 2 to Dec 4)

| Day | Deliverable | Done Criteria |
| --- | --- | --- |
| **Day 1 (Dec 2)** | DB migration, `SellerService`, and `CatalogService` seller CRUD methods | Migration runs on staging; `test_domain_boundaries.py` passes; Jackson can build |
| **Day 2 (Dec 3)** | `purchase.fulfilled` payload, `PATCH /admin/orders/{id}/payout`, and OpenAPI export | EX and Jackson connect cleanly on the local stack |
| **Day 3 (Dec 4)** | Full end-to-end test (Telegram list, storefront negotiation, Stripe test payment, seller alert) | **Code Freeze**; ready for live selling on Dec 5 |
| **Dec 5 to Dec 7** | Live selling with classmates and friends, pitch deck, and demo video | Real sales and feedback ready for the hackathon pitch |
