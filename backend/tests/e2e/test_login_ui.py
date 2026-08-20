"""
Browser E2E tests (Playwright) for cookie-based login.

Skipped automatically when the frontend is not reachable at E2E_BASE_URL
(default http://localhost:3000). Run with frontend + backend up:

  E2E_BASE_URL=http://localhost:3000 \\
  E2E_LOGIN_EMAIL=admin E2E_LOGIN_PASSWORD='…' \\
  pytest tests/e2e/test_login_ui.py -m e2e -v
"""

from __future__ import annotations

import os
import urllib.request

import pytest

pytest.importorskip("playwright", reason="install playwright for browser e2e tests")

from playwright.sync_api import sync_playwright

pytestmark = pytest.mark.e2e

BASE_URL = os.getenv("E2E_BASE_URL", "http://localhost:3000").rstrip("/")
LOGIN_EMAIL = os.getenv("E2E_LOGIN_EMAIL", "admin")
LOGIN_PASSWORD = os.getenv("E2E_LOGIN_PASSWORD", "admin")


def _frontend_reachable() -> bool:
    try:
        urllib.request.urlopen(f"{BASE_URL}/login", timeout=2)
        return True
    except Exception:
        return False


requires_frontend = pytest.mark.skipif(
    not _frontend_reachable(),
    reason=f"Frontend not reachable at {BASE_URL}/login",
)


def _submit_login(page, email: str, password: str) -> None:
    """Fill and submit after hydration; Enter is more reliable than button click."""
    page.goto(f"{BASE_URL}/login", wait_until="networkidle")
    page.locator("[data-testid='email-input']").fill(email)
    page.locator("[data-testid='password-input']").fill(password)
    with page.expect_response(
        lambda r: "/api/auth/login" in r.url and r.request.method == "POST",
        timeout=20000,
    ):
        page.locator("[data-testid='password-input']").press("Enter")


@requires_frontend
class TestLoginUiE2E:
    @pytest.fixture
    def page(self):
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context()
            page = context.new_page()
            page.set_default_timeout(20000)
            try:
                yield page
            finally:
                context.close()
                browser.close()

    def test_unauthenticated_redirects_to_login(self, page):
        page.goto(f"{BASE_URL}/settings", wait_until="domcontentloaded")
        page.wait_for_function(
            "() => window.location.pathname.startsWith('/login')"
        )
        assert "/login" in page.url

    def test_login_failure_shows_error(self, page):
        _submit_login(page, "nobody@example.com", "WrongPassword123!")
        error = page.locator("[data-testid='login-error']")
        error.wait_for()
        text = error.text_content()
        assert text and len(text) > 0

    def test_login_success_sets_httponly_cookie(self, page):
        _submit_login(page, LOGIN_EMAIL, LOGIN_PASSWORD)
        page.wait_for_function(
            "() => !window.location.pathname.startsWith('/login')",
            timeout=20000,
        )

        cookies = page.context.cookies()
        access = next((c for c in cookies if c.get("name") == "access_token"), None)
        assert access is not None, "expected HttpOnly access_token cookie"
        assert access.get("httpOnly") is True

        token = page.evaluate(
            "() => localStorage.getItem('auth_token') || localStorage.getItem('access_token')"
        )
        assert token is None

    def test_analysis_nav_highlights_after_login(self, page):
        _submit_login(page, LOGIN_EMAIL, LOGIN_PASSWORD)
        page.wait_for_function(
            "() => !window.location.pathname.startsWith('/login')",
            timeout=20000,
        )
        page.goto(f"{BASE_URL}/analysis", wait_until="networkidle")
        header = page.locator("header")
        header.wait_for()
        text = header.inner_text()
        assert "Analysis" in text or "Reviews" in text
