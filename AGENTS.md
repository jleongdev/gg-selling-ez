# Agent Guide — gg-selling-ez Monorepo

This repository is the hackathon version of `nego-lah`, built for the **YTL AI Labs / ILMU Hackathon** ([competition page](https://hackathon.ilmu.ai/competitions/2)).

---

## 0. Hackathon Goal, Product, and Team

### Problem
Selling unused second-hand items on Carousell, Facebook Marketplace, or Mudah.my takes manual work.
Sellers must write titles, write descriptions, research prices, and answer buyer messages.

### Product (Zero-Human-Interaction Marketplace)
1. **Seller Flow (Telegram Bot):**
   - Sellers do not install an app or open a dashboard.
   - Sellers send item photos to the Telegram bot.
   - The multimodal AI creates a 3-language draft (title, description, condition, listing price, floor price).
   - After seller approval, the backend publishes the item to the storefront and sends the live URL.
   - When the item sells, the backend notifies the seller on Telegram and by optional email.
2. **Buyer Flow (Storefront and AI Negotiation):**
   - Buyers browse the storefront and negotiate with the AI agent in real time.
   - The server enforces the floor price and negotiation ratchet.
   - Buyers pay through Stripe Checkout (Carousell-style escrow).

### Team Ownership (Code Freeze: Dec 4 · Hackathon Due: Dec 7)

| Member | Role | Focus Area | PRD |
| --- | --- | --- | --- |
| **Terry** | PM / Backend | Multi-seller consignment refactor, repo setup, live selling, pitch | [PRD-TERRY](docs/prd/PRD-TERRY-backend-refactor.md) |
| **EX** | Frontend | React / Next.js storefront (`frontend/`) and dedicated Admin Console (`admin/`) | [PRD-EX](docs/prd/PRD-EX-frontend.md) |
| **Jackson** | Backend | Telegram bot webhook and listing agent inside `backend/` | [PRD-JACKSON](docs/prd/PRD-JACKSON-telegram-bot.md) |
| **Jerry ** | DevOps | 3 Vercel deployments (`frontend/`, `backend/`, `admin/`), CI/CD, Infisical | [PRD-JERRY](docs/prd/PRD-JERRY-devops.md) |

### Quickstart
Run the setup script once after you clone the repository:

```bash
# macOS
chmod +x scripts/setup.sh && ./scripts/setup.sh

# Windows (PowerShell)
powershell -ExecutionPolicy Bypass -File .\scripts\setup.ps1
```

Then run `mise run dev` to start Redis, Mailpit, FastAPI (`:8000`), and Frontend (`:3000`).

---

## 1. Documentation Style — ASD-STE100 (Simplified Technical English)

Write all documentation, PRDs, specs, ADRs, and README files in **ASD-STE100 Simplified Technical English**:
- Keep instructions to **20 words or fewer** per sentence.
- Keep descriptions to **25 words or fewer** per sentence.
- Use **active voice** and **imperative verbs** for instructions (for example: "Run `mise run dev`").
- Put **one instruction** in each sentence.
- Use simple, exact words. Do not use idioms, slang, or filler words.
- Use vertical lists for steps and multiple items.

---

## 2. Spec-First Development (LeanSpec)

Keep specs short (under 2,000 tokens).

1. Create or update a spec in `docs/specs/SPEC-XXX-<name>.md` before you build a feature or fix a complex bug.
2. Use YAML frontmatter (`id:`, `title:`, `status:`, `tags:`).
3. Include only:
   - **Context and Objectives**
   - **Acceptance Criteria**
   - **Technical Design and Contracts**
   - **Implementation Files**
4. Record major architectural decisions in `docs/adr/`.
5. Run `mise run docs:openapi` after you change FastAPI routes.

---

## 3. Domain Boundary Discipline (Modular Monolith)

The backend uses three layers:

```
core/      Shared infrastructure (config, cache, connectors, logging, CSRF,
           broadcast, email, bus). Must not import domains/ or console/.
domains/   Five bounded contexts. All business logic lives here.
console/   Composition root for screens that need multiple domains.
           May import every domain. No domain may import console/.
```

Follow the strict domain layer order (SPEC-097, ADR-0030):

```
identity (0)  <  catalog (1)  <  billing (2)  <  negotiation (3)
```

- Import only from domains **strictly below** the current domain.
- Respect table ownership: `items`→catalog · `orders`,`transactions`→billing · `messages`,`chat_settings`,`conversations`→negotiation · `user_profiles`,`admin_audit_log`→identity.
- Add every new table to `TABLE_OWNER` in `backend/tests/test_domain_boundaries.py`.
- Write literal table names: use `client.table("messages")`, not `client.table(name)`.
- Call downward through package exports: `from domains.billing import BillingService`.
- Send upward events through `core/bus.py` (`bus.emit`, `bus.on`, `bus.ask`, `bus.provides`). Register handlers in `main.py`.
- Keep domain `__init__.py` lazy with `domains/_lazy.py` (`lazy_getattr`).
- Put multi-domain adapters (such as the Telegram bot) in `domains/webhooks/` or `console/`, and call downward through services and `core/bus.py`.
- Verify boundaries with `uv run pytest tests/test_domain_boundaries.py`.

---

## 4. Frontend Architecture (React / Next.js)

`frontend/` hosts the buyer e-commerce storefront, and `admin/` hosts the Admin Console as a separate Vercel project (`ADMIN_URL`).

Follow these backend integration rules:
- **API Contract:** Read [`docs/api/openapi.json`](docs/api/openapi.json) or `http://localhost:8000/docs`.
- **Server-Side Cookie Auth (SPEC-093, ADR-0028):** Do not install `@supabase/supabase-js`. FastAPI sets httpOnly cookies (`nl_sid`, `admin_sid`). Send `credentials: 'include'` on every request and send the CSRF cookie (`nl_csrf` or `csrf_token`) in the `X-CSRF-Token` header on mutations.
- **Realtime via SSE (SPEC-094):** Use `new EventSource(url, { withCredentials: true })` for chat messages and typing indicators.
- **Dev Server:** Keep `bun dev` on port `3000` inside `frontend/`.

---

## 5. Secrets and Environment Variables

- Never commit secrets, service-role keys, Telegram bot tokens, or API keys.
- Manage secrets in Infisical Cloud (`.infisical.yaml`, paths `/Backend`, `/Frontend`, and `/Admin`).
- Run `infisical login` once to unlock dev secrets.
- Use `backend/.env.example` as a template for local development without Infisical.

---

## 6. Security Requirements

Follow [`docs/security/ANTI_PATTERNS.md`](docs/security/ANTI_PATTERNS.md):
- **CSRF:** Enforce `verify_csrf_token` on `/admin` mutations and `verify_user_csrf_token` on buyer mutations. Only signature-verified webhooks (Stripe, Resend, Telegram secret token) are exempt.
- **No Credentials in URLs:** Never pass tokens in query strings.
- **Fail-Closed Queries:** Reject requests when `user_id` or `seller_telegram_id` is missing.
- **Protect Floor Price:** Never expose `min_price` to clients or in agent prompts.
- **Allowlist External URLs:** Validate external links before rendering them in chat.

---

## Essential Commands (`mise`)

Run these commands from the repository root:

```bash
mise run dev           # Start Redis, Mailpit, FastAPI (:8000), and Frontend (:3000)
mise run test          # Run backend and frontend test suites
mise run test:backend  # Run backend pytest suite
mise run test:frontend # Run frontend tests
mise run lint          # Run backend and frontend linters
mise run typecheck     # Run frontend typecheck
mise run db:validate   # Validate Supabase migration filenames and versions
mise run docs:openapi  # Regenerate docs/api/openapi.json
```
