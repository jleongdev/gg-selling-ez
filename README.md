# gg-selling-ez

**gg-selling-ez** is a zero-human-interaction second-hand marketplace built for the [YTL AI Labs / ILMU Hackathon](https://hackathon.ilmu.ai/competitions/2).

Sellers send item photos to a Telegram bot.
The AI creates a 3-language listing and publishes it to the storefront.
Buyers browse the storefront, negotiate prices with an AI agent, and pay through Stripe Checkout.

---

## Quickstart

Run one setup script after you clone the repository.
The script installs `mise`, Docker/OrbStack, Redis (macOS), `uv`, `bun`, `node`, `infisical`, `lefthook`, and `supabase`.
It also creates `backend/.venv`, installs git hooks, and runs `infisical login`.

```bash
# macOS
chmod +x scripts/setup.sh && ./scripts/setup.sh

# Windows (PowerShell)
powershell -ExecutionPolicy Bypass -File .\scripts\setup.ps1
```

Open a new terminal and start the local stack:

```bash
mise run dev
```

| Service | URL |
| --- | --- |
| Storefront and Admin Console | `http://localhost:3000` |
| Backend API and Swagger UI | `http://localhost:8000/docs` |
| Local Email Sink (Mailpit) | `http://localhost:8025` |

These are the default ports. When a port is busy, `mise run dev` uses the next free port.
The services still connect to each other on the new ports.
- Run `mise run dev:ports:show` to see the ports in use.
- Run `mise run stop` to stop the backend and frontend on those ports.

---

## Team PRDs (Code Freeze: Dec 4)

- **Terry (PM and Backend Refactor):** [PRD-TERRY-backend-refactor.md](docs/prd/PRD-TERRY-backend-refactor.md)
- **EX (Frontend — React / Next.js):** [PRD-EX-frontend.md](docs/prd/PRD-EX-frontend.md)
- **Jackson (Telegram Bot and Agent):** [PRD-JACKSON-telegram-bot.md](docs/prd/PRD-JACKSON-telegram-bot.md)
- **Jerry  (DevOps — Vercel and CI/CD):** [PRD-JERRY-devops.md](docs/prd/PRD-JERRY-devops.md)

---

## Documentation and Standards

- Read [AGENTS.md](AGENTS.md) before you change code or documentation.
- Write all documentation, specs, and PRDs in **ASD-STE100 Simplified Technical English**.
- Inspect the API contract in [docs/api/openapi.json](docs/api/openapi.json).
