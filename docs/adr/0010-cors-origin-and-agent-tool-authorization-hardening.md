# ADR-0010: CORS Origin and Agent Tool Authorization Hardening

- Status: Accepted

## Context

Following an audit of customer data exposure vectors inspired by recent Malaysian e-commerce data breaches, we identified three authorization and origin boundaries to harden:

1. **Vercel Preview CORS Origin Scope:**
   In `backend/main.py`, `_ORIGIN_REGEX` permitted all subdomains under `vercel.app` (`r"^https://([a-zA-Z0-9_-]+\.)*vercel\.app$"`).
   Paired with `allow_credentials=True`, this opened cross-origin access to any third-party site hosted on Vercel (`https://<attacker>.vercel.app`).
   Credentialed browser requests from those sites could read sensitive JSON responses such as orders, chats, and user profiles.
2. **AI Tool Order Authorization (IDOR):**
   In `backend/agent/tools/payment.py`, `collect_shipping_info` accepted an `order_id` parameter and updated delivery details using only `.eq('id', order_id)`.
   The function did not verify that the order belonged to the active session (`buyer_id == user_id`), allowing cross-tenant shipping address hijacking.
3. **PII Logging:**
   Plaintext recipient phone numbers and physical addresses were written to standard application logs, creating exposure risks in log aggregators and Sentry traces.

## Decision

1. **Eliminate Regex in Production and Scope Previews in Non-Production:**
   In `backend/main.py`, set `_ORIGIN_REGEX` to `None` in production (`IS_PROD = True`).
   Production API requests accept only explicit canonical domains in `_PROD_ORIGINS` (`https://gg-selling-ez.app`, `https://www.gg-selling-ez.app`, and the production `*.vercel.app` origins).
   In non-production environments, `_ORIGIN_REGEX` restricts preview origins to project-scoped Vercel preview URLs (`r"^https://gg-selling-ez(-[a-zA-Z0-9_-]+)?\.vercel\.app$"`).
   Arbitrary `*.vercel.app` domains are rejected across all environments.
2. **Enforce Buyer ID Scoping in `collect_shipping_info`:**
   Retrieve the authenticated user via `agent.context.get_user_id()`.
   When present, chain `.eq('buyer_id', user_id)` onto the database update query.
   If the order does not belong to the active user, the update matches zero rows and returns an error.
3. **Mask Sensitive Customer PII in Tool Logs:**
   In `collect_shipping_info`, mask phone numbers (for example, `012****89`) and truncate addresses before writing to `logger.info`.

## Consequences

- **Security:** Closes the cross-origin authenticated read vulnerability on `*.vercel.app` and prevents order hijacking via the conversational agent.
- **Privacy and Compliance:** Eliminates plaintext PII in logs, aligning with Malaysian Personal Data Protection Act 2010 (PDPA) security standards.
- **Compatibility:** The frontend on `https://gg-selling-ez.app`, `https://gg-selling-ez.vercel.app`, and project preview URLs (`https://gg-selling-ez-pr-12.vercel.app`) continues to work without client-side changes.
