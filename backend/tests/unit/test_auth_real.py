"""Real end-to-end tests for the DB-backed authentication flow.

Unlike ``test_authentication.py`` (which is self-mocking theater left over
from the beta period), these tests exercise the actual FastAPI app, the real
``user_service``, and a real SQLAlchemy session bound to an in-memory SQLite
database.
"""

from __future__ import annotations

import os
import uuid

import pytest
from fastapi.testclient import TestClient


pytestmark = pytest.mark.unit


@pytest.fixture
def auth_client(test_client, test_db):
    """Expose both the TestClient and the session used by the app."""
    return test_client, test_db


def _unique_email() -> str:
    return f"user-{uuid.uuid4().hex[:8]}@example.com"


def _create_user(db, *, email: str, password: str, is_active: bool = True, is_superuser: bool = False):
    from app.services import user_service

    user = user_service.create_user(db, email=email, password=password, is_superuser=is_superuser)
    if not is_active:
        user.is_active = False
        db.commit()
    return user


class TestLogin:
    def test_login_success_returns_bearer_token(self, auth_client):
        client, db = auth_client
        email = _unique_email()
        _create_user(db, email=email, password="CorrectHorseBattery9!")

        res = client.post(
            "/api/auth/login",
            json={"email": email, "password": "CorrectHorseBattery9!"},
        )

        assert res.status_code == 200, res.text
        body = res.json()
        assert body["token_type"] == "cookie"
        assert "user" in body
        assert body["user"]["email"] == email
        assert body["expires_in"] > 0
        # HttpOnly cookie set
        assert "access_token" in res.cookies

    def test_login_token_endpoint_returns_bearer(self, auth_client):
        client, db = auth_client
        email = _unique_email()
        _create_user(db, email=email, password="CorrectHorseBattery9!")

        res = client.post(
            "/api/auth/login/token",
            json={"email": email, "password": "CorrectHorseBattery9!"},
        )
        assert res.status_code == 200, res.text
        body = res.json()
        assert body["token_type"] == "bearer"
        assert body["access_token"]

    def test_login_with_wrong_password_returns_401(self, auth_client):
        client, db = auth_client
        email = _unique_email()
        _create_user(db, email=email, password="CorrectHorseBattery9!")

        res = client.post(
            "/api/auth/login",
            json={"email": email, "password": "WrongPassword123!"},
        )

        assert res.status_code == 401
        # Error message must not disclose whether the email exists.
        assert "invalid" in res.json()["detail"].lower()

    def test_login_for_unknown_email_returns_401(self, auth_client):
        client, _ = auth_client
        res = client.post(
            "/api/auth/login",
            json={"email": "nope@example.com", "password": "SomePassword123!"},
        )
        assert res.status_code == 401
        assert "invalid" in res.json()["detail"].lower()

    def test_login_for_inactive_user_returns_401(self, auth_client):
        client, db = auth_client
        email = _unique_email()
        _create_user(
            db, email=email, password="CorrectHorseBattery9!", is_active=False
        )
        res = client.post(
            "/api/auth/login",
            json={"email": email, "password": "CorrectHorseBattery9!"},
        )
        assert res.status_code == 401

    def test_login_payload_is_case_insensitive_on_email(self, auth_client):
        client, db = auth_client
        email = _unique_email()
        _create_user(db, email=email, password="CorrectHorseBattery9!")

        res = client.post(
            "/api/auth/login",
            json={"email": email.upper(), "password": "CorrectHorseBattery9!"},
        )
        assert res.status_code == 200

    def test_login_validates_request_shape(self, auth_client):
        client, _ = auth_client
        res = client.post("/api/auth/login", json={"email": "not-an-email"})
        assert res.status_code == 422


class TestMeEndpoint:
    def test_me_with_valid_token_returns_user(self, auth_client):
        client, db = auth_client
        email = _unique_email()
        _create_user(db, email=email, password="CorrectHorseBattery9!")
        token = client.post(
            "/api/auth/login/token",
            json={"email": email, "password": "CorrectHorseBattery9!"},
        ).json()["access_token"]

        res = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})

        assert res.status_code == 200
        assert res.json()["email"] == email.lower()

    def test_me_with_cookie_returns_user(self, auth_client):
        client, db = auth_client
        email = _unique_email()
        _create_user(db, email=email, password="CorrectHorseBattery9!")
        login = client.post(
            "/api/auth/login",
            json={"email": email, "password": "CorrectHorseBattery9!"},
        )
        assert login.status_code == 200
        res = client.get("/api/auth/me")
        assert res.status_code == 200
        assert res.json()["email"] == email.lower()

    def test_me_without_token_returns_401(self, auth_client):
        client, _ = auth_client
        res = client.get("/api/auth/me")
        assert res.status_code == 401

    def test_me_with_tampered_token_returns_401(self, auth_client):
        client, _ = auth_client
        res = client.get(
            "/api/auth/me", headers={"Authorization": "Bearer not.a.jwt"}
        )
        assert res.status_code == 401

    def test_me_for_deactivated_user_returns_401(self, auth_client):
        client, db = auth_client
        email = _unique_email()
        user = _create_user(db, email=email, password="CorrectHorseBattery9!")
        token = client.post(
            "/api/auth/login/token",
            json={"email": email, "password": "CorrectHorseBattery9!"},
        ).json()["access_token"]

        # Deactivate after login — subsequent requests must fail.
        user.is_active = False
        db.commit()

        res = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert res.status_code == 401


class TestRegistration:
    def test_register_is_disabled_by_default(self, auth_client):
        client, _ = auth_client
        # ALLOW_SELF_REGISTRATION is unset in conftest, so registration is off.
        res = client.post(
            "/api/auth/register",
            json={"email": _unique_email(), "password": "CorrectHorseBattery9!"},
        )
        assert res.status_code == 403

    def test_register_creates_user_when_enabled(self, auth_client, monkeypatch):
        client, _ = auth_client
        import app.routers.auth as auth_module

        monkeypatch.setattr(auth_module, "ALLOW_SELF_REGISTRATION", True)

        email = _unique_email()
        res = client.post(
            "/api/auth/register",
            json={"email": email, "password": "CorrectHorseBattery9!"},
        )
        assert res.status_code == 201, res.text
        assert res.json()["email"] == email.lower()

    def test_register_rejects_weak_password(self, auth_client, monkeypatch):
        client, _ = auth_client
        import app.routers.auth as auth_module

        monkeypatch.setattr(auth_module, "ALLOW_SELF_REGISTRATION", True)

        res = client.post(
            "/api/auth/register",
            json={"email": _unique_email(), "password": "short"},
        )
        # Pydantic min_length=12 catches this before user_service does.
        assert res.status_code == 422


class TestAdminUsers:
    def test_admin_can_create_and_list_users(self, auth_client):
        client, db = auth_client
        admin_email = _unique_email()
        _create_user(
            db,
            email=admin_email,
            password="CorrectHorseBattery9!",
            is_superuser=True,
        )
        login = client.post(
            "/api/auth/login",
            json={"email": admin_email, "password": "CorrectHorseBattery9!"},
        )
        assert login.status_code == 200

        new_email = _unique_email()
        res = client.post(
            "/api/users",
            json={
                "email": new_email,
                "password": "CorrectHorseBattery9!",
                "name": "Teammate",
                "is_superuser": False,
            },
        )
        assert res.status_code == 201, res.text
        assert res.json()["email"] == new_email.lower()

        listed = client.get("/api/users")
        assert listed.status_code == 200
        emails = [u["email"] for u in listed.json()]
        assert new_email.lower() in emails

    def test_non_admin_cannot_create_users(self, auth_client):
        client, db = auth_client
        email = _unique_email()
        _create_user(db, email=email, password="CorrectHorseBattery9!", is_superuser=False)
        client.post(
            "/api/auth/login",
            json={"email": email, "password": "CorrectHorseBattery9!"},
        )
        res = client.post(
            "/api/users",
            json={
                "email": _unique_email(),
                "password": "CorrectHorseBattery9!",
            },
        )
        assert res.status_code == 403
    def test_hashes_are_salted_and_verifiable(self):
        from app.services import user_service

        hash1 = user_service.hash_password("CorrectHorseBattery9!")
        hash2 = user_service.hash_password("CorrectHorseBattery9!")
        assert hash1 != hash2  # different salts
        assert user_service.verify_password("CorrectHorseBattery9!", hash1)
        assert user_service.verify_password("CorrectHorseBattery9!", hash2)
        assert not user_service.verify_password("WrongPassword!123", hash1)

    def test_password_policy_enforcement(self):
        from app.services import user_service

        with pytest.raises(user_service.InvalidPasswordError):
            user_service.validate_password_policy("short")
        with pytest.raises(user_service.InvalidPasswordError):
            user_service.validate_password_policy("alllowercase1!")
        with pytest.raises(user_service.InvalidPasswordError):
            user_service.validate_password_policy("AllLettersNoDigits!")
        # A valid one raises nothing.
        user_service.validate_password_policy("ValidPassword1!")

    def test_malformed_hash_does_not_crash_verify(self):
        from app.services import user_service

        assert user_service.verify_password("whatever", "not-a-real-hash") is False
