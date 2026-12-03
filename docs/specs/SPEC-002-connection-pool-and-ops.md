---
id: SPEC-001
title: Database Connection Pool, Infisical Multi-Folder Secrets & API Domain
status: complete
priority: high
tags: [database, connection-pool, infisical, api-domain]
assigned: agent
---

# Context & Objectives
1. **Database Connection Pool**: Audit Supabase Data API (PostgREST HTTP) usage across the stack. The frontend has zero Data API calls. In the backend, 21 modules currently query via `admin_supabase.table(...)`. We establish an `asyncpg` connection pool foundation using `DATABASE_URL` (Supabase pooler on port 6543/5432) to replace HTTP REST with direct binary PostgreSQL pooling.
2. **Infisical Multi-Folder Secrets**: The user created `/Frontend`, `/Admin`, and `/Backend` folders in Infisical Cloud. We update `mise.toml` to inject `--path=/Backend` for backend tasks and `--path=/Frontend` for frontend tasks.
3. **API URL Migration**: Migrate the backend URL in frontend configuration from `https://gg-selling-ez.app/api` to `https://api.gg-selling-ez.app`, with appropriate CORS and cookie settings.

# Acceptance Criteria
- [x] Audit report identifies all remaining Supabase Data API call sites.
- [x] `core/database.py` establishes an asynchronous PostgreSQL connection pool using `DATABASE_URL` with connection healthchecks.
- [x] `mise.toml` tasks run with `infisical run --env=dev --path=/Backend` (backend) and `--path=/Frontend` (frontend) with seamless fallback.
- [x] Frontend default production API base URL points to `https://api.gg-selling-ez.app`, and backend CORS + cookies allow cross-subdomain interaction.
