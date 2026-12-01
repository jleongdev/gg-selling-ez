---
id: SPEC-118
title: Migrate Backend HTTP Client from httpx to httpx2
status: complete
priority: medium
tags: [dependencies, http, backend, observability]
assigned: agent
---

# Context & Objectives

Replace direct usage of legacy `httpx` with `httpx2` (Pydantic's actively maintained continuation) across the backend application, scripts, and test suite, following the official migration guide (`https://pydantic.dev/docs/httpx2/get-started/migration/`).

Because `httpx` and `httpx2` use distinct module namespaces, transitive dependencies that still rely on legacy `httpx` (such as `supabase` / `supabase-auth`) continue to work alongside `httpx2`.

# Acceptance Criteria

- [x] `backend/pyproject.toml` declares `httpx2>=2.16.0` instead of `httpx>=0.28.1`, and `backend/uv.lock` is updated cleanly.
- [x] All direct HTTP client calls, timeouts, exception handlers, and helper scripts use `httpx2`.
- [x] `backend/core/telemetry.py` enables `Httpx2Integration()` alongside `HttpxIntegration()` (so both direct `httpx2` calls and transitive `httpx` calls from Supabase are instrumented in Sentry).
- [x] `backend/domains/identity/user_session.py` treats both `httpx2.TransportError` and `httpx.TransportError` as transient errors (since `supabase-auth` still raises `httpx.TransportError` transitively).
- [x] All backend test fixtures (`backend/conftest.py`) and test modules use `httpx2` (`ASGITransport`, `AsyncClient`, `MockTransport`, `Response`, exceptions, and patches).
- [x] Full backend test suite (`pytest` with coverage >= 88%, including `test_domain_boundaries.py`) and `ruff` lint pass.

# Technical Design & Contracts

- **Dependency swap:** Replace `"httpx>=0.28.1"` with `"httpx2>=2.16.0"` in `backend/pyproject.toml` and regenerate `backend/uv.lock`.
- **Direct imports:** Replace `import httpx` / `from httpx import ...` with `import httpx2` / `from httpx2 import ...` across production modules, scripts, and tests.
- **Transitive compatibility:**
  - `user_session._is_transient()` checks `(AuthRetryableError, httpx2.TransportError, httpx.TransportError)` so transient network errors from `supabase-auth` remain non-destructive.
  - `telemetry.init_telemetry()` registers `Httpx2Integration()` in addition to `HttpxIntegration()`.

# TDD Scenarios

- Existing unit and integration tests for `core/email_service.py`, `core/media.py`, `core/security.py`, `domains/identity/user_session.py`, `domains/negotiation/llm_factory.py`, `domains/webhooks/routes.py`, ASGI test clients (`conftest.py`, `test_main.py`, `test_user_csrf.py`, `test_ip_rate_limit_middleware.py`), and `test_domain_boundaries.py` all pass under `httpx2`.

# Implementation Files

- `backend/pyproject.toml`
- `backend/uv.lock`
- `backend/core/email_service.py`
- `backend/core/media.py`
- `backend/core/security.py`
- `backend/core/telemetry.py`
- `backend/domains/identity/user_session.py`
- `backend/domains/negotiation/llm_factory.py`
- `backend/domains/webhooks/routes.py`
- `backend/scripts/diagnose_resend.py`
- `backend/scripts/sync_cdn_assets.py`
- `backend/conftest.py`
- `backend/tests/test_admin_login_turnstile.py`
- `backend/tests/test_core_media.py`
- `backend/tests/test_dynamic_llm_factory.py`
- `backend/tests/test_email_service.py`
- `backend/tests/test_ip_rate_limit_middleware.py`
- `backend/tests/test_main.py`
- `backend/tests/test_routes_webhooks.py`
- `backend/tests/test_security_audit_2026_11_20.py`
- `backend/tests/test_security_turnstile.py`
- `backend/tests/test_user_csrf.py`
- `backend/tests/test_user_session.py`
