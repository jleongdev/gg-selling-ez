# System Architecture

`gg-selling-ez` is a zero-human-interaction second-hand consignment marketplace built for the YTL AI Labs / ILMU Hackathon.

---

## High-Level Topology

```mermaid
flowchart LR
    Sellers["Telegram Sellers"] --> Webhook["Telegram Bot Webhook (/webhooks/telegram)"]
    Webhook --> Backend
    Buyers["Buyers (React / Next.js)"] --> Backend["FastAPI Backend (Vercel)"]
    Admins["Admins (Admin Console)"] --> Backend

    Backend --> ILMU["ILMU AI Cloud (ilmu-v3.1 / ilmu-vision-v1.3)"]
    Backend --> Supabase["Supabase (Postgres + Auth)"]
    Backend --> Redis["Upstash Redis (Sessions, rate limits, bot state)"]
    Backend --> R2["Cloudflare R2 (Item images CDN)"]
    Backend --> Stripe["Stripe Checkout (Escrow payments)"]
    Backend --> Email["Resend / Mailpit (Transactional emails)"]
```

---

## Backend Modular Monolith (`backend/`)

The backend uses three strict layers enforced by `backend/tests/test_domain_boundaries.py`:

```
core/      Shared infrastructure (env, cache, connector, csrf, media, email_service, bus).
           Imports nothing from domains/ or console/.
domains/   Five bounded contexts:
           identity (0) < catalog (1) < billing (2) < negotiation (3) < webhooks (4)
console/   Composition root for multi-domain admin screens.
           May import every domain. No domain may import console/.
```

- **Downward calls** go through domain package exports (`from domains.catalog import CatalogService`).
- **Upward events** go through `core/bus.py` (`bus.emit`, `bus.subscribe`, `bus.ask`, `bus.register_provider`), wired in `backend/main.py`.
- **Lazy exports:** Every `domains/<name>/__init__.py` uses `domains/_lazy.py` (`lazy_getattr`) to keep cold starts fast.

---

## Key Design Decisions

- **Consignment with Stripe Escrow:** Telegram users own items (`items.seller_telegram_id`). Buyers pay through the platform's Stripe Checkout. Admins track and mark seller payouts (`orders.seller_payout_status`).
- **Server-Side Cookie Auth:** FastAPI brokers Supabase Auth and sets httpOnly cookies (`nl_sid`, `admin_sid`). The browser never stores a Supabase JWT.
- **Realtime via SSE:** Chat replies and typing indicators stream over Server-Sent Events (`EventSource` with `withCredentials: true`).
- **Cloud-Only ILMU AI:** All negotiation, vision, and pricing calls use ILMU AI's OpenAI-compatible API (`https://api.ilmu.ai/v1`).
