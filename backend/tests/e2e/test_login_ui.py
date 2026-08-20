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
import urllib.error
import urllib.request

import pytest

pytest.importorskip("playwright", reason="install playwright for browser e2e tests")

from playwright.async_api import async_playwright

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


@requires_frontend
class TestLoginUiE2E:
    @pytest.fixture(scope="class")
    async def browser(self):
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            yield browser
            await browser.close()

    @pytest.fixture
    async def page(self, browser):
        context = await browser.new_context()
        page = await context.new_page()
        yield page
        await context.close()

    async def test_unauthenticated_redirects_to_login(self, page):
        await page.goto(f"{BASE_URL}/settings")
        await page.wait_for_url("**/login**", timeout=15000)
        assert "/login" in page.url

    async def test_login_failure_shows_error(self, page):
        await page.goto(f"{BASE_URL}/login")
        await page.fill("[data-testid='email-input']", "nobody@example.com")
        await page.fill("[data-testid='password-input']", "WrongPassword123!")
        await page.click("[data-testid='login-button']")
        error = page.locator("[data-testid='login-error']")
        await error.wait_for(timeout=10000)
        text = await error.text_content()
        assert text and len(text) > 0

    async def test_login_success_sets_httponly_cookie(self, page):
        await page.goto(f"{BASE_URL}/login")
        await page.fill("[data-testid='email-input']", LOGIN_EMAIL)
        await page.fill("[data-testid='password-input']", LOGIN_PASSWORD)
        await page.click("[data-testid='login-button']")
        # After success, leave /login
        await page.wait_for_function(
            "() => !window.location.pathname.startsWith('/login')",
            timeout=20000,
        )

        cookies = await page.context.cookies()
        access = next((c for c in cookies if c.get("name") == "access_token"), None)
        assert access is not None, "expected HttpOnly access_token cookie"
        assert access.get("httpOnly") is True

        # localStorage must not hold the JWT
        token = await page.evaluate(
            "() => localStorage.getItem('auth_token') || localStorage.getItem('access_token')"
        )
        assert token is None
