# Getting Started

Follow this tutorial to set up `gg-selling-ez` locally, start the stack, and verify the API and email sink.

---

## 1. One-Command Setup

Run the setup script once after you clone the repository.
The script installs `mise`, Docker/OrbStack, Redis (macOS), `uv`, `bun`, `node`, `infisical`, `lefthook`, and `supabase`.
It also creates `backend/.venv`, installs git hooks, and runs `infisical login`.

```bash
# macOS
chmod +x scripts/setup.sh && ./scripts/setup.sh

# Windows (PowerShell)
powershell -ExecutionPolicy Bypass -File .\scripts\setup.ps1
```

Open a new terminal after setup completes.

---

## 2. Start the Local Stack

Run one command from the repository root:

```bash
mise run dev
```

This starts Redis, Mailpit, FastAPI (`:8000`), and Frontend (`:3000`, once `frontend/package.json` is scaffolded) with secrets injected from Infisical `dev /Backend` and `dev /Frontend`.

| URL | Service |
| --- | --- |
| `http://localhost:3000` | React / Next.js Storefront and Admin Console |
| `http://localhost:8000/docs` | FastAPI Swagger UI |
| `http://localhost:8025` | Mailpit (local email sink for dev) |

---

## 3. Verify the Backend

```bash
curl -s http://localhost:8000/health
curl -s http://localhost:8000/ready
mise run test:backend
```

---

## 4. Grant Yourself Admin Access (Optional)

1. Register an account through `/auth/register` or the storefront `/register` page.
2. Promote your account to admin:

```bash
cd backend
infisical run --env=dev --path=/Backend -- uv run python -m scripts.promote_admin grant you@example.com
```

3. Sign in at the Admin Dashboard (`/login` on `ADMIN_URL`) and read your 2FA OTP code in Mailpit (`http://localhost:8025`).

---

## Troubleshooting

- **`Infisical login expired`:** Run `infisical login` and retry `mise run dev`.
- **Windows: `mise.exe` fails with `An Application Control policy has blocked this file`:** Windows Smart App Control is blocking the unsigned `mise` binary (the same applies to `uv`, `bun`, `node` via mise, and `supabase`). Open **Windows Security → App & browser control → Smart App Control settings**, set it to **Off**, then re-run `scripts/setup.ps1` (restart Windows if `mise` is still blocked). On Windows 11 build 26200 with the April 2026 update or later, Smart App Control can be switched back on afterwards without reinstalling Windows.
- **`/ready` returns 503:** Verify Redis is running (`redis-cli ping` on macOS, or ensure Docker Desktop is running on Windows).
- **No emails in Mailpit:** Start OrbStack (macOS) or Docker Desktop (Windows) and rerun `mise run dev`.
- **ILMU AI errors:** Verify `ILMU_API_KEY` is set in Infisical `dev /Backend`.
