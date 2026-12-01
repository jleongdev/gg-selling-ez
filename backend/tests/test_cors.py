from fastapi.testclient import TestClient

from main import app

client = TestClient(app)


def test_cors_preflight_allows_vercel_preview_domain():
    response = client.options(
        "/items",
        headers={
            "Origin": "https://gg-selling-ez.vercel.app",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "Authorization, Content-Type",
        },
    )
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "https://gg-selling-ez.vercel.app"
    assert response.headers.get("access-control-allow-credentials") == "true"


def test_cors_preflight_allows_branch_preview_vercel_domain():
    response = client.options(
        "/items",
        headers={
            "Origin": "https://preview-123-gg-selling-ez.vercel.app",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "https://preview-123-gg-selling-ez.vercel.app"


def test_cors_rejects_unauthorized_domain():
    response = client.options(
        "/items",
        headers={
            "Origin": "https://malicious-site.com",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert response.headers.get("access-control-allow-origin") is None


def test_cors_rejects_unauthorized_pages_dev_domain():
    response = client.options(
        "/items",
        headers={
            "Origin": "https://attacker.pages.dev",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert response.headers.get("access-control-allow-origin") is None


def test_cors_production_mode_allows_configured_frontend_and_rejects_unknown(monkeypatch):
    import importlib

    import main

    monkeypatch.setenv("ENV", "production")
    monkeypatch.setenv("FRONTEND_URL", "https://gg-selling-ez.vercel.app")
    monkeypatch.delenv("CORS_ORIGINS", raising=False)
    try:
        reloaded = importlib.reload(main)
        prod_client = TestClient(reloaded.app)

        allowed = prod_client.options(
            "/items",
            headers={
                "Origin": "https://gg-selling-ez.vercel.app",
                "Access-Control-Request-Method": "GET",
            },
        )
        assert allowed.status_code == 200
        assert allowed.headers.get("access-control-allow-origin") == "https://gg-selling-ez.vercel.app"

        blocked = prod_client.options(
            "/items",
            headers={
                "Origin": "https://attacker.pages.dev",
                "Access-Control-Request-Method": "GET",
            },
        )
        assert blocked.headers.get("access-control-allow-origin") is None
    finally:
        monkeypatch.undo()
        importlib.reload(main)


def test_defense_middleware_413_still_carries_cors_headers():
    """
    Regression: RequestDefenseMiddleware short-circuits oversized uploads with
    a 413 *before* calling call_next. CORSMiddleware must still wrap the 413
    response with Access-Control-* headers for allowed origins.
    """
    oversized = 16 * 1024 * 1024
    response = client.post(
        "/items",
        headers={
            "Origin": "https://gg-selling-ez.vercel.app",
            "Content-Length": str(oversized),
        },
        content=b"x" * 100,
    )
    assert response.status_code == 413
    assert response.headers.get("access-control-allow-origin") == "https://gg-selling-ez.vercel.app"


def test_defense_middleware_413_omits_cors_headers_for_disallowed_origin():
    oversized = 16 * 1024 * 1024
    response = client.post(
        "/items",
        headers={
            "Origin": "https://malicious-site.com",
            "Content-Length": str(oversized),
        },
        content=b"x" * 100,
    )
    assert response.status_code == 413
    assert response.headers.get("access-control-allow-origin") is None


def test_cors_does_not_let_browsers_send_cf_connecting_ip():
    """SPEC-104 SEC-02: the client IP is Cloudflare's to state, never the page's."""
    response = client.options(
        "/items",
        headers={
            "Origin": "https://gg-selling-ez.vercel.app",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "CF-Connecting-IP",
        },
    )
    allowed = (response.headers.get("access-control-allow-headers") or "").lower()
    assert "cf-connecting-ip" not in allowed
