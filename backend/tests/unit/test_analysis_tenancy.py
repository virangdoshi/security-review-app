"""Analysis ownership isolation tests."""

from __future__ import annotations

import uuid
from datetime import datetime

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client(monkeypatch, tmp_path):
    db_path = tmp_path / "tenancy.db"
    monkeypatch.setenv("SECRET_KEY", "ci-test-secret-key-must-be-at-least-32-chars-long")
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_path}")
    monkeypatch.setenv("SKIP_STARTUP_INDEXING", "true")
    monkeypatch.setenv("ENVIRONMENT", "test")
    monkeypatch.setenv("JWT_ISSUER", "security-review-app")
    monkeypatch.setenv("JWT_AUDIENCE", "security-review-app")

    # Reset settings cache after env change
    from app.config import get_settings

    get_settings.cache_clear()

    from app.database import AnalysisTable, Base, SessionLocal, engine
    from app.main import app
    from app.services import user_service

    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    with SessionLocal() as db:
        user_a = user_service.create_user(
            db,
            email=f"a-{uuid.uuid4().hex[:8]}@example.com",
            password="SecurePass123!",
            name="User A",
        )
        user_b = user_service.create_user(
            db,
            email=f"b-{uuid.uuid4().hex[:8]}@example.com",
            password="SecurePass123!",
            name="User B",
        )
        analysis_id = str(uuid.uuid4())
        db.add(
            AnalysisTable(
                id=analysis_id,
                document_id=str(uuid.uuid4()),
                timestamp=datetime.utcnow(),
                status="completed",
                components=[],
                threats=[],
                findings=[],
                detailed_risks=[],
                gap_analysis={},
                summary={},
                confidence_score=0.5,
                analysis_metadata={"document_title": "Owned by A"},
                user_id=user_a.id,
            )
        )
        db.commit()
        ids = {
            "analysis": analysis_id,
            "a_email": user_a.email,
            "b_email": user_b.email,
        }

    with TestClient(app) as c:
        yield c, ids

    get_settings.cache_clear()


def _login(client: TestClient, email: str) -> None:
    r = client.post("/api/auth/login", json={"email": email, "password": "SecurePass123!"})
    assert r.status_code == 200, r.text


def test_owner_can_read_analysis(client):
    c, ids = client
    _login(c, ids["a_email"])
    r = c.get(f"/api/analysis/analyze/{ids['analysis']}")
    assert r.status_code == 200


def test_other_user_cannot_read_analysis(client):
    c, ids = client
    _login(c, ids["b_email"])
    r = c.get(f"/api/analysis/analyze/{ids['analysis']}")
    assert r.status_code == 404


def test_other_user_cannot_delete_analysis(client):
    c, ids = client
    _login(c, ids["b_email"])
    r = c.delete(f"/api/analysis/analyses/{ids['analysis']}")
    assert r.status_code == 404
