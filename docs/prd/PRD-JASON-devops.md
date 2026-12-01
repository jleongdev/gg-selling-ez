# PRD: DevOps — Vercel Deployments, CI/CD, and Secrets

- **Owner:** Jason (DevOps Lead)
- **Build Window:** Dec 2 to Dec 4 (Code Freeze: **Dec 4, 23:59**)
- **Related PRDs:** [Terry (Backend Refactor)](PRD-TERRY-backend-refactor.md) · [EX (Frontend)](PRD-EX-frontend.md) · [Jackson (Telegram Bot)](PRD-JACKSON-telegram-bot.md)

---

## 1. Objective

Deploy EX's frontend and the FastAPI backend (with Jackson's Telegram webhook) on Vercel.
Provision Cloudflare R2 storage, create the Telegram bot, store all secrets in Infisical Cloud, and configure `.github/workflows/ci.yml` so live selling runs smoothly from Dec 5 to Dec 7.

---

## 2. Vercel Deployment Plan

1. **Storefront Project (`frontend/`):**
   - Set Root Directory to `frontend`.
   - Use the default Vercel domain (`https://<storefront-project>.vercel.app`).
   - Enable Preview deployments for PRs and Production deployments for `main`.
   - Set `NEXT_PUBLIC_API_URL` to the Vercel backend URL (`https://<backend-project>.vercel.app`).
2. **Admin Console Project:**
   - Use a separate Vercel project and its default Vercel domain (`https://<admin-project>.vercel.app`).
   - Add both `*.vercel.app` frontend origins to backend CORS allowed origins and set `ADMIN_COOKIE_SECURE=true` and `CSRF_COOKIE_SECURE=true`.
3. **Backend Project (`backend/`):**
   - Set Root Directory to `backend` with FastAPI entrypoint `main:app`.
   - Use the default Vercel domain (`https://<backend-project>.vercel.app`).
   - Set `USER_COOKIE_SECURE=true`, `USER_COOKIE_SAMESITE=lax`, and `FRONTEND_URL` to the storefront `*.vercel.app` URL.
   - Verify SSE streaming works on the deployed backend.
   - Register the Telegram webhook (`setWebhook`) to `https://<backend-project>.vercel.app/webhooks/telegram` with `secret_token`.
   - Register the Stripe webhook to `https://<backend-project>.vercel.app/payment/webhook/stripe`.
4. **Managed Services (via Infisical secrets):**
   - Supabase (Postgres and Auth)
   - Upstash Redis (`REDIS_URL` with `rediss://`)
   - Cloudflare R2 (item images)
   - Stripe (Checkout and webhooks)
   - Resend (emails)

---

## 3. CI/CD Pipeline (`.github/workflows/ci.yml`)

Create a fast PR check workflow in `.github/workflows/ci.yml`:

1. **Backend job:**
   - Run `uv sync`.
   - Run `uv run ruff check .`.
   - Run `uv run pytest`.
   - Run `uv run python scripts/validate_migrations.py`.
2. **Frontend job** (after `frontend/package.json` exists):
   - Run `bun install --frozen-lockfile`.
   - Run `bun run lint` and `bun run typecheck`.
   - Run `bun run build`.
3. **Secrets Sync:**
   - Sync Infisical `/Backend` and `/Frontend` secrets to Vercel (including `TELEGRAM_BOT_TOKEN`, `TELEGRAM_WEBHOOK_SECRET`, and Cloudflare R2 keys).

---

## 4. Milestones (Dec 2 to Dec 4)

| Day | Deliverable | Done Criteria |
| --- | --- | --- |
| **Day 1 (Dec 2)** | Provision Cloudflare R2 + Telegram bot + Infisical `/Backend` (`dev` & `prod`), create Vercel projects (`backend/`, `frontend/`), and test `/health` and `/ready` | Backend is live on HTTPS; Jackson and EX have R2 and Telegram secrets in Infisical `dev` |
| **Day 2 (Dec 3)** | Write `.github/workflows/ci.yml` and point Telegram (`setWebhook`) and Stripe webhooks to the Vercel backend URL | PR checks pass; Telegram and Stripe webhooks work on live HTTPS |
| **Day 3 (Dec 4)** | Verify CORS, cookies (`nl_sid`, `nl_csrf`, `admin_sid`, `csrf_token`), SSE streaming, and both storefront + admin `*.vercel.app` URLs | **Code Freeze**; production stack is ready for Dec 5 to Dec 7 live selling |

---

## 5. Setup Tutorial: Cloudflare R2, Telegram Bot, and Infisical Secrets

Follow these steps to set up image storage, Telegram bot credentials, and Infisical secrets.

### Prerequisites

Make sure you have these accounts and tools before you start:
- A Cloudflare account with **R2 Object Storage** enabled.
- A Telegram account.
- Access to the team's Infisical Cloud project.
- The `infisical` CLI installed (run `./scripts/setup.sh` or `.\scripts\setup.ps1` once).

### 5.1 Prepare Cloudflare R2 (Dev and Prod Buckets)

Use separate buckets for `dev` and `prod` so test uploads never mix with live store images.

1. **Create the buckets:**
   - Open the Cloudflare dashboard and select **R2 Object Storage**.
   - Click **Create bucket** and create `gg-selling-ez-media-dev` (for `dev`).
   - Repeat the step to create `gg-selling-ez-media` (for `prod`).
2. **Enable public read access:**
   - Open each bucket and go to **Settings** > **Public Access**.
   - Enable **Public Development URL** (`https://pub-<id>.r2.dev`).
   - Copy each URL as `MEDIA_CDN_URL` (remove any trailing `/`).
3. **Add a CORS policy on both buckets:**
   - Open each bucket's **Settings** > **CORS Policy** tab.
   - Allow all origins (`"*"`) for hackathon dev speed:

```json
[
  {
    "AllowedOrigins": ["*"],
    "AllowedMethods": ["GET", "HEAD"],
    "AllowedHeaders": ["*"],
    "MaxAgeSeconds": 86400
  }
]
```

4. **Create bucket-scoped API tokens (one for `dev`, one for `prod`):**
   - In Cloudflare **R2 Object Storage**, click **Manage R2 API Tokens** > **Create API Token**.
   - Set **Permissions** to **Object Read & Write**.
   - Under **Specify bucket(s)**, select **Apply to specific buckets only** and choose only that environment's bucket.
   - Click **Create API Token** and copy:
     - **Account ID** → `R2_ACCOUNT_ID`
     - **Access Key ID** → `R2_ACCESS_KEY_ID`
     - **Secret Access Key** → `R2_SECRET_ACCESS_KEY`

| Secret Key | Dev Value | Prod Value |
| --- | --- | --- |
| `R2_ACCOUNT_ID` | Your Cloudflare Account ID | Your Cloudflare Account ID |
| `R2_ACCESS_KEY_ID` | Dev R2 Access Key ID | Prod R2 Access Key ID |
| `R2_SECRET_ACCESS_KEY` | Dev R2 Secret Access Key | Prod R2 Secret Access Key |
| `R2_BUCKET` | `gg-selling-ez-media-dev` | `gg-selling-ez-media` |
| `MEDIA_CDN_URL` | `https://pub-<dev-id>.r2.dev` | `https://pub-<prod-id>.r2.dev` |

### 5.2 Create the Telegram Bot and Webhook Secret

Create two bots if possible: one for `dev` testing and one for `prod` live selling.

1. **Create a bot with BotFather:**
   - Open Telegram and start a chat with `@BotFather`.
   - Send `/newbot`.
   - Enter a display name (for example, `gg-selling-ez Seller Bot`).
   - Enter a unique username that ends in `bot` (for example, `gg_selling_ez_bot`).
   - Copy the HTTP API token → `TELEGRAM_BOT_TOKEN`.
2. **Generate a 32-byte hex webhook secret (`TELEGRAM_WEBHOOK_SECRET`):**

```bash
# macOS / Linux
openssl rand -hex 32
```

```powershell
# Windows PowerShell
-join ((1..32) | ForEach-Object { '{0:x2}' -f (Get-Random -Maximum 256) })
```

3. **Register the Telegram webhook (after Vercel backend deploys):**

```bash
curl -X POST "https://api.telegram.org/bot<TELEGRAM_BOT_TOKEN>/setWebhook" \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://<backend-project>.vercel.app/webhooks/telegram",
    "secret_token": "<TELEGRAM_WEBHOOK_SECRET>"
  }'
```

4. **Verify Telegram accepted the webhook:**

```bash
curl "https://api.telegram.org/bot<TELEGRAM_BOT_TOKEN>/getWebhookInfo"
```

### 5.3 Store Secrets in Infisical Cloud and Sync to Vercel

Run all Infisical commands from the repository root so `.infisical.yaml` selects the project automatically.

1. **Log in to Infisical:**

```bash
infisical login
```

2. **Set `dev` secrets (`/Backend`):**

```bash
infisical secrets set --env=dev --path=/Backend \
  R2_ACCOUNT_ID="<cloudflare-account-id>" \
  R2_ACCESS_KEY_ID="<dev-r2-access-key-id>" \
  R2_SECRET_ACCESS_KEY="<dev-r2-secret-access-key>" \
  R2_BUCKET="gg-selling-ez-media-dev" \
  MEDIA_CDN_URL="https://pub-<dev-id>.r2.dev" \
  TELEGRAM_BOT_TOKEN="<dev-telegram-bot-token>" \
  TELEGRAM_WEBHOOK_SECRET="<dev-webhook-secret>"
```

3. **Set `prod` secrets (`/Backend`):**

```bash
infisical secrets set --env=prod --path=/Backend \
  R2_ACCOUNT_ID="<cloudflare-account-id>" \
  R2_ACCESS_KEY_ID="<prod-r2-access-key-id>" \
  R2_SECRET_ACCESS_KEY="<prod-r2-secret-access-key>" \
  R2_BUCKET="gg-selling-ez-media" \
  MEDIA_CDN_URL="https://pub-<prod-id>.r2.dev" \
  TELEGRAM_BOT_TOKEN="<prod-telegram-bot-token>" \
  TELEGRAM_WEBHOOK_SECRET="<prod-webhook-secret>"
```

4. **Verify secret injection:**

```bash
infisical secrets --env=dev --path=/Backend
infisical run --env=dev --path=/Backend -- true
```

5. **Sync Infisical to Vercel:**
   - Open the Infisical Cloud dashboard and go to **Integrations** > **Vercel**.
   - Link `dev` (`/Backend` and `/Frontend`) to Vercel **Preview** and **Development**.
   - Link `prod` (`/Backend` and `/Frontend`) to Vercel **Production**.
   - Never commit `.env` files or raw tokens to Git.
