"""The CSRF cookie must reach storefront JS when the API runs on a sibling host."""

import pytest

from core.env import _shared_cookie_domain


@pytest.mark.parametrize(
    ("frontend", "api", "expected"),
    [
        ("https://www.gg-selling-ez.app/", "https://api.gg-selling-ez.app/", ".gg-selling-ez.app"),
        ("https://gg-selling-ez.app", "https://api.gg-selling-ez.app", ".gg-selling-ez.app"),
        ("http://localhost:3000", "http://localhost:8000", None),
        ("http://127.0.0.1:3000", "http://127.0.0.1:8000", None),
        ("https://a.vercel.app", "https://b.vercel.app", None),
        ("https://shop.example.com", "https://api.other.com", None),
        ("", "https://api.gg-selling-ez.app", None),
    ],
)
def test_shared_cookie_domain(frontend, api, expected):
    assert _shared_cookie_domain(frontend, api) == expected


@pytest.mark.parametrize(
    ("frontend", "expected"),
    [
        ("https://www.gg-selling-ez.app/", "gg-selling-ez <noreply@gg-selling-ez.app>"),
        ("https://gg-selling-ez.app", "gg-selling-ez <noreply@gg-selling-ez.app>"),
        ("http://localhost:3000", None),
        ("http://127.0.0.1:3000", None),
        (None, None),
    ],
)
def test_default_sender_comes_from_the_storefront_domain(frontend, expected):
    from core.env import _default_sender

    assert _default_sender(frontend) == expected
