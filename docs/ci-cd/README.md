# CI/CD and Deployment

All three web surfaces deploy on **Vercel** using default `*.vercel.app` domains, with secrets managed in **Infisical Cloud**.
See [PRD-JASON-devops.md](../prd/PRD-JASON-devops.md) for the full deployment and setup tutorial.

---

## Vercel Projects

| Project | Root Directory | URL Pattern |
| --- | --- | --- |
| Storefront | `frontend/` | `https://<storefront-project>.vercel.app` |
| Admin Console | Admin console project | `https://<admin-project>.vercel.app` |
| FastAPI Backend + Telegram Webhook | `backend/` | `https://<backend-project>.vercel.app` |

---

## GitHub Actions CI (`.github/workflows/ci.yml`)

Every pull request runs:

1. **Backend Checks:**
   - `uv sync`
   - `uv run ruff check .`
   - `uv run pytest`
   - `uv run python scripts/validate_migrations.py`
2. **Frontend Checks** (once `frontend/package.json` exists):
   - `bun install --frozen-lockfile`
   - `bun run lint` and `bun run typecheck`
   - `bun run build`

---

## Secrets Management (Infisical Cloud)

- Never commit `.env` files or API keys to Git.
- Store secrets in Infisical Cloud under `/Backend` and `/Frontend` for both `dev` and `prod`.
- Sync Infisical to Vercel through the Infisical Vercel integration (`dev` → Preview/Development, `prod` → Production).
- Use `REDIS_URL=redis://localhost:6379` in `dev` and Upstash TLS (`rediss://...`) in `prod`.
- Keep `SMTP_HOST` and `SMTP_PORT` unset in `prod` so production emails send via Resend instead of Mailpit.
