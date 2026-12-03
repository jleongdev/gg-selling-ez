---
id: SPEC-046
title: Security Audit Remediation
status: in-progress
priority: high
tags: [security, edge, identity, telemetry, agent, pwa]
assigned: agent
---

# Context & Objectives

The  security audit reported nine findings.
Each was checked against the code before fixing; where the audit's mechanism or impact was wrong,
the fix targets what is actually true, and the verdict is recorded here.

| ID | Verdict | Fix |
|---|---|---|
| SEC-03 | Confirmed | Ban lookup fails closed |
| SEC-04 | **Rule dead, impact overstated.** No backend route starts with `/api/`, but a request no route matches is never handled by the worker, so nothing was cached. | Delete the rule; assert no rule claims the API origin |
| SEC-05 | Confirmed | Account-wide admin login ceiling |
| SEC-06 | Confirmed | Scrub credential fields from request bodies |
| SEC-07 | Confirmed | Fence and neutralise search output |
| SEC-08 | Confirmed; the client already caps at 50 (`utils/schemas.ts`) | Server enforces the same 50 |
| SEC-09 | **Mostly not true.** Every Redis write in production code carries a TTL except `payment:cleanup_queue`, which the cleanup loop drains. | Ops: Upstash storage alert; no code |

# Acceptance Criteria

- [x] SEC-03: `_is_user_banned` raises 503 when the lookup fails, and caches nothing; it never returns "not banned" on error.
- [x] SEC-04: No runtime-caching rule matches any URL on the API origin; the dead `/api/` rule is gone.
- [x] SEC-05: Admin login is limited per account (20 / 15 min, case-insensitive) across all IPs, checked after the per-IP limit (5) so one address cannot exhaust it.
- [x] SEC-06: `password`, `current_password`, `new_password`, `code`, `handle`, `token_hash`, `otp` are filtered from `request.data` by `scrub_event`.
- [x] SEC-07: `web_search` wraps results in an untrusted-data fence, strips the fence tags and role/system markers from result text, and caps each snippet's length.
- [x] SEC-08: `PUT /user/{id}/profile` returns 400 for a display name over 50 characters after trimming.

# TDD Scenarios

- [x] PWA: API-origin URLs (including `.png`-suffixed paths) match no rule.
- [x] `web_search` output is fenced; an injected closing fence tag in a result is neutralised; long snippets are truncated.
- [x] Profile: 51-char name → 400 and no write; padded 50-char name is stored trimmed.
- [x] Ban lookup error → 503 with `Retry-After`, nothing cached; admin account ceiling trips across IPs, ignores email case, and is not spent by one IP; telemetry body and header scrub.

# Implementation Files

- `backend/main.py`, `backend/core/ip.py`, `backend/domains/negotiation/tools/payment.py`, `backend/domains/identity/routes.py`
- `backend/domains/identity/auth_middleware.py`, `backend/domains/identity/admin_session.py`, `backend/core/telemetry.py`
- `backend/tests/test_user_csrf.py` — its positive path had passed only because its unpatched ban lookup crashed and failed open
