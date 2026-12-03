# ADR-0003: Multi-Folder Infisical Secrets and Dedicated API Domain

- Status: Accepted
- Deciders: Terry (owner), AI Agent

## Context

Managing environment variables across development, staging, and production required a unified, auditable secret management workflow.
Sensitive credentials for Supabase, Stripe, ILMU AI, Resend, Turnstile, and Sentry needed strict separation between frontend and backend.

Simultaneously:
- The backend required a dedicated subdomain (`api.gg-selling-ez.app`) to isolate the API service from the frontend (`gg-selling-ez.app`).
- Database access required a transition from Supabase PostgREST HTTP Data API to persistent PostgreSQL connection pooling via `asyncpg`.

### Decision Drivers

- **Least Privilege Secret Injection:** The frontend receives only client-safe public keys, while the backend receives private service keys from separate Infisical folder paths (`/backend` and `/frontend`).
- **Domain Cleanliness:** `api.gg-selling-ez.app` serves backend services, and `gg-selling-ez.app` serves the frontend.
- **Connection Pooling:** Persistent binary PostgreSQL connections via `DATABASE_URL` reduce HTTP round-trip latency on database queries.

## Decision

1. **Infisical Multi-Folder Injection:**
   - Tasks in `mise.toml` run `infisical run --env=dev --path=/backend` for backend services and `--path=/frontend` for frontend services, with fallback to local `.env`.
2. **API Subdomain Configuration:**
   - The frontend points `apiBaseUrl` to `https://api.gg-selling-ez.app` in production.
   - Admin session and CSRF cookies support `ADMIN_COOKIE_DOMAIN=.gg-selling-ez.app` for cross-subdomain sharing.
   - CORS allows `https://gg-selling-ez.app` and `https://api.gg-selling-ez.app` with credentials enabled.
3. **PostgreSQL Connection Pool:**
   - We installed `asyncpg>=0.30.0` and added connection pool lifecycle helpers (`init_db_pool`, `close_db_pool`, `get_db_connection`) in `backend/core/database.py` using `DATABASE_URL`.

## Consequences

- **Positive:** Centralized, auditable secret rotation via Infisical Cloud; clean boundary between API and frontend; high-throughput database connection pooling.
- **Negative:** Developers must authenticate the Infisical CLI on local workstations.
