---
id: SPEC-000
title: gg-selling-ez System Architecture and AI Negotiation Engine
status: complete
priority: high
tags: [architecture, leanspec, system-design, ilmu-ai, modular-monolith, vercel]
---

# Context and Objectives

`gg-selling-ez` is a zero-human-interaction second-hand marketplace for the YTL AI Labs / ILMU Hackathon.
Sellers submit item photos through a Telegram bot without installing an app or opening a dashboard.
Buyers browse the Next.js storefront, negotiate with an autonomous AI agent in real time, and pay through Stripe Checkout.

The platform deploys as three Vercel Hobby plan projects (`frontend/`, `admin/`, and `backend/`) backed by managed cloud services.
The backend is a FastAPI modular monolith (`backend/main.py`) powered by YTL AI Labs' **ILMU AI** (`ilmu-v3.1` and `ilmu-vision-v1.3`).

---

# Acceptance Criteria

- [x] **Cloud-Only ILMU AI:** Chat, tool calling, and vision turns route to `https://api.ilmu.ai/v1` via `llm_session()` bounded by an `asyncio.Semaphore`.
- [x] **Strict Private Floor Protection:** Seller `min_price` stays hidden at the database level and in agent tool outputs (`evaluate_offer`).
- [x] **Optimistic Claim-at-Payment (ADR-0001):** Items stay available during checkout; an atomic conditional `UPDATE` claims the item or refunds concurrent losers.
- [x] **Modular Monolith Boundaries (ADR-0023):** Business logic stays in `domains/` with acyclic downward imports (`identity < catalog < billing < negotiation`).
- [x] **Server-Side Cookie Auth and SSE (ADR-0021):** FastAPI sets httpOnly cookies (`nl_sid`, `admin_sid`) and streams chat events over SSE; the frontend never imports `@supabase/supabase-js`.

---

# Technical Design and Contracts

## 1. End-to-End System Architecture

```mermaid
graph TB
    subgraph Clients["Clients and Seller Channel"]
        Browser["Browser Client"]
        Telegram["Telegram Bot"]
    end

    subgraph Vercel["Vercel Hobby Plan (3 Projects)"]
        Frontend["frontend/ (Next.js Storefront)"]
        Admin["admin/ (Next.js Admin Console)"]
        FastAPI["backend/ (FastAPI Modular Monolith)"]
    end

    subgraph CloudServices["Managed Cloud Services"]
        ILMU["ILMU AI Cloud (ilmu-v3.1 / ilmu-vision-v1.3)"]
        Supabase[("Supabase (PostgreSQL + Auth)")]
        Redis[("Upstash Redis (Sessions / Locks / Rate Limits)")]
        Blob["Vercel Blob (Media CDN)"]
        Stripe["Stripe (Checkout + Webhooks)"]
        Resend["Resend (Transactional Email)"]
        Infisical["Infisical Cloud (/Backend, /Frontend, /Admin)"]
    end

    Browser -->|"HTTPS"| Frontend
    Browser -->|"HTTPS"| Admin
    Browser -->|"REST + SSE + Cookies"| FastAPI
    Telegram -->|"Webhook + Secret Token"| FastAPI

    FastAPI -->|"Chat and Vision"| ILMU
    FastAPI <-->|"asyncpg Pool / RLS"| Supabase
    FastAPI <-->|"rediss://"| Redis
    FastAPI -->|"Upload / Media Keys"| Blob
    FastAPI <-->|"Checkout / Webhooks"| Stripe
    FastAPI -->|"Seller Alerts"| Resend
    Infisical -.->|"Sync Secrets"| Vercel
```

## 2. Negotiation Agent Graph (LangGraph)

The negotiation engine runs as a unified ReAct agent in `backend/domains/negotiation/bot.py` (ADR-0019).

```mermaid
graph TD
    User(["Buyer Chat Message"]) --> Agent["Customer Agent (Unified ReAct Agent)"]

    subgraph DirectTools["Direct Domain Tools"]
        CatalogTools["Catalog: items.py"]
        NegoTools["Negotiation: negotiation.py (evaluate_offer)"]
        MarketTools["Listing and Pricing: image_analyzer.py, market_price.py, listing_pipeline.py"]
        PaymentTools["Orders and Stripe: payment.py, orders.py"]
    end

    Agent -->|"direct tool call"| CatalogTools
    Agent -->|"direct tool call"| NegoTools
    Agent -->|"direct tool call"| MarketTools
    Agent -->|"direct tool call"| PaymentTools

    classDef agent fill:#10b981,stroke:#047857,color:#fff
    classDef tool fill:#f59e0b,stroke:#b45309,color:#fff

    class Agent agent
    class CatalogTools,NegoTools,MarketTools,PaymentTools tool
```

## 3. Concurrency and Domain Layering

- **LLM Concurrency:** `llm_session()` pins `ProviderInfo` (`cloud_ilmu`) in a `ContextVar` and acquires a per-worker `asyncio.Semaphore` (`ILMU_MAX_CONCURRENCY`, default `8`).
- **Domain Order:** `identity (0) < catalog (1) < billing (2) < negotiation (3)`.
- **Upward Events:** Domains emit upward events through `core/bus.py` instead of importing higher layers.

---

# Implementation Files

- `backend/main.py` — FastAPI application entrypoint and Vercel deployment target
- `backend/domains/negotiation/llm_factory.py` — ILMU AI client construction and `llm_session()` concurrency guard
- `backend/domains/negotiation/bot.py` — LangGraph unified ReAct negotiation agent
- `backend/domains/negotiation/tools/negotiation.py` — Floor-price guardrail tool (`evaluate_offer`)
- `backend/domains/billing/services.py` — Stripe checkout links and optimistic claim-at-payment
- `backend/domains/webhooks/routes.py` — Telegram and external webhook entrypoints
- `backend/tests/test_domain_boundaries.py` — Acyclic domain boundary and table ownership enforcement
- `backend/tests/test_dynamic_llm_factory.py` — ILMU AI session and model factory tests
- `backend/tests/test_agent_floor_confidentiality.py` — Floor confidentiality guardrail tests
- `backend/tests/test_routes_payment.py` — Payment and optimistic lock tests
