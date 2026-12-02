# How-To: Grant or Revoke Admin Access

Use this guide to grant or revoke Admin Dashboard access for a Supabase user account.
Admins can moderate storefront items, view AI chats, and mark consignment seller payouts as paid.

---

## Prerequisites

- The target user must already have a registered account in Supabase Auth.
- You must be logged in to Infisical (`infisical login`) so the script can load `SUPABASE_URL` and `ADMIN_SUPABASE_KEY`.

---

## Grant Admin Access

Run from the repository root:

```bash
# Development / staging
cd backend
infisical run --env=dev --path=/Backend -- uv run python -m scripts.promote_admin grant you@example.com

# Production
infisical run --env=prod --path=/Backend -- uv run python -m scripts.promote_admin grant you@example.com
```

---

## Revoke Admin Access

```bash
cd backend
infisical run --env=dev --path=/Backend -- uv run python -m scripts.promote_admin revoke you@example.com
```

---

## Verify

1. Open the Admin Dashboard login page (`http://localhost:3001/login` locally, or your deployed `https://<admin-project>.vercel.app/login` URL).
2. Sign in with your email and password.
3. Enter the one-time verification code sent to Mailpit (`http://localhost:8025` in dev) or your email inbox (in prod).
