"""Auth + rate-limit integration checks (core gate).

Rate limiting is exercised with the limiter temporarily enabled for a single
client; default conftest keeps limits off for the rest of the suite.
"""

from __future__ import annotations

import os
import uuid

import pytest
from fastapi.testclient import TestClient


pytestmark = pytest.mark.unit


def _unique_email() -> str:
    return f"rl-{uuid.uuid4().hex[:8]}@example.com"


def _create_user(db, *, email: str, password: str):
    from app.services import user_service

    return user_service.create_user(db, email=email, password=password)


class TestAuthAndVersioning:
    def test_login_and_me_via_api_v1(self, test_client: TestClient, test_db):
        email = _unique_email()
        _create_user(test_db, email=email, password="CorrectHorseBattery9!")

        login = test_client.post(
            "/api/v1/auth/login/token",
            json={"email": email, "password": "CorrectHorseBattery9!"},
        )
        assert login.status_code == 200, login.text
        token = login.json()["access_token"]

        me = test_client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert me.status_code == 200, me.text
        assert me.json()["email"] == email

    def test_unauthenticated_analysis_rejected(self, test_client: TestClient):
        res = test_client.get("/api/analysis/analyses")
        assert res.status_code in (401, 403)


class TestLoginRateLimit:
    def test_login_rate_limit_trips(self, test_client: TestClient, test_db):
        from app.rate_limit import limiter

        email = _unique_email()
        _create_user(test_db, email=email, password="CorrectHorseBattery9!")

        was_enabled = limiter.enabled
        limiter.enabled = True
        # Reset storage so prior suite traffic does not count.
        try:
            storage = getattr(limiter, "_storage", None)
            if storage is not None and hasattr(storage, "reset"):
                storage.reset()
        except Exception:
            pass

        try:
            statuses = []
            for _ in range(12):
                res = test_client.post(
                    "/api/auth/login",
                    json={"email": email, "password": "wrong-password-xx"},
                )
                statuses.append(res.status_code)
            assert 429 in statuses, f"expected 429 among {statuses}"
        finally:
            limiter.enabled = was_enabled
            # Keep suite default: limits off unless explicitly re-enabled.
            if os.getenv("DISABLE_RATE_LIMIT", "").lower() in ("1", "true", "yes"):
                limiter.enabled = False
