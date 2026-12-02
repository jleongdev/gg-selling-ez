# Repository Structure

`gg-selling-ez` is a monorepo containing the FastAPI backend, the React/Next.js frontend, Supabase migrations, onboarding scripts, and documentation.

---

## Top-Level Layout

```
gg-selling-ez/
├── AGENTS.md                 # Engineering, ASD-STE100, and domain boundary rules
├── README.md                 # Project overview and quickstart
├── mise.toml                 # Toolchain (uv, bun, node, infisical, lefthook, supabase) & tasks
├── .infisical.yaml           # Infisical Cloud project binding
├── lefthook.yml              # Git pre-commit (ruff) and pre-push (pytest) hooks
├── scripts/
│   ├── setup.sh              # One-command macOS onboarding script
│   └── setup.ps1             # One-command Windows onboarding script
├── backend/
│   ├── main.py               # FastAPI entrypoint, lifespan, and bus wiring
│   ├── core/                 # Shared infrastructure (env, cache, connector, csrf, media, bus)
│   ├── domains/              # Bounded contexts: identity, catalog, billing, negotiation, webhooks
│   ├── console/              # Admin composition root (mounts protected /admin/* routers)
│   ├── templates/emails/     # Jinja2 email templates (gg-selling-ez Indigo design)
│   ├── scripts/              # Ops scripts (promote_admin, run_migrations, validate_migrations)
│   └── tests/                # Pytest test suite and domain boundary enforcement
├── frontend/                 # React / Next.js storefront & Admin Console (built by EX)
├── supabase/
│   ├── config.toml           # Supabase project config
│   ├── migrations/           # Append-only SQL migrations
│   └── templates/            # Supabase Auth email templates
└── docs/
    ├── prd/                  # Team PRDs (Terry, EX, Jackson, Jerry )
    ├── api/                  # OpenAPI schema (openapi.json) and API guide
    ├── architecture/         # System and ILMU AI agent architecture
    ├── ci-cd/                # Vercel deployment and CI/CD guide
    ├── data/                 # Table ownership and security boundaries
    ├── flows/                # Seller, buyer, and consignment payout flows
    ├── how-to/               # Task-focused operational guides
    ├── security/             # Security anti-patterns
    ├── specs/                # LeanSpecs
    └── adr/                  # Architectural Decision Records
```
