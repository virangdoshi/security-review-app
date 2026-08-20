"""Unauthenticated access must be rejected on protected API routes."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setenv("SECRET_KEY", "ci-test-secret-key-must-be-at-least-32-chars-long")
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'authfix.db'}")
    monkeypatch.setenv("SKIP_STARTUP_INDEXING", "true")
    monkeypatch.setenv("ENVIRONMENT", "test")
    monkeypatch.setenv("JWT_ISSUER", "security-review-app")
    monkeypatch.setenv("JWT_AUDIENCE", "security-review-app")
    monkeypatch.setenv(
        "FERNET_KEY", "alJZ5w8iWUWWP5aCYUzyZOGuMjucD1-SNKkKcXweGIA="
    )
    from app.config import get_settings

    get_settings.cache_clear()
    from app.database import Base, engine
    from app.main import app

    Base.metadata.create_all(bind=engine)
    with TestClient(app) as c:
        yield c
    get_settings.cache_clear()


def test_unauthenticated_api_keys_blocked(client: TestClient):
    assert client.get("/api/users/api-keys").status_code == 401
    assert client.post(
        "/api/users/api-keys",
        json={"provider": "openai", "api_key": "sk-test", "key_name": "t"},
    ).status_code == 401


def test_unauthenticated_analyses_blocked(client: TestClient):
    assert client.get("/api/analysis/analyses").status_code == 401


def test_unauthenticated_documents_blocked(client: TestClient):
    assert client.get("/api/documents/documents").status_code == 401
