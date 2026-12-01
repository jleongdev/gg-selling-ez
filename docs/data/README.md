# Data Model and Table Ownership

The backend uses **Supabase Postgres** for durable state and **Redis / Upstash Redis** for ephemeral sessions, rate limits, and Telegram bot state.
Every table belongs to exactly one domain, enforced by `backend/tests/test_domain_boundaries.py` (`TABLE_OWNER`).

---

## Table Ownership Map

| Table | Owner Domain | Purpose |
| --- | --- | --- |
| `user_profiles` | `identity` | Buyer and admin profile metadata |
| `admin_audit_log` | `identity` | Audit trail for every admin mutation |
| `telegram_sellers` | `identity` | Telegram seller profiles (`telegram_id`, `username`, `display_name`, optional `phone`, `email`, `duitnow_id`) |
| `items` | `catalog` | Storefront listings, `seller_telegram_id` FK, `translations`, and confidential `min_price` |
| `orders` | `billing` | Stripe-paid orders, shipment tracking, `seller_payout_status` (`pending` / `paid`), and `seller_paid_at` |
| `transactions` | `billing` | Completed payment records |
| `messages` | `negotiation` | Append-only buyer–AI chat transcript and tool traces |
| `chat_settings` | `negotiation` | Per-buyer AI on/off toggle and unread watermarks |
| `conversations` | `negotiation` | Legacy archived chat table (read-only) |

---

## Security Boundaries

- **Column Privileges on `items`:** Postgres revokes `SELECT` on `min_price`, `buyer_id`, and `deleted_at` for `anon` and `authenticated`. Only the backend service role reads `min_price`.
- **RLS on `telegram_sellers`:** Only the backend service role accesses `telegram_sellers`. Public item responses expose only safe attribution fields (`seller_display_name`, `seller_username`, optional `seller_phone`).
- **Migrations:** Add new schema changes as append-only files in `supabase/migrations/YYYYMMDDHHMMSS_<name>.sql` and validate with `mise run db:validate`.
