"""Analysis and document ownership isolation tests (dependency-override based)."""

from __future__ import annotations

import uuid
from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import AnalysisTable, Base, DocumentTable, get_db
from app.main import app
from app.services import user_service


@pytest.fixture
def tenancy_client(monkeypatch):
    """Isolated SQLite DB with StaticPool so TestClient worker threads can share it."""
    monkeypatch.setenv("SECRET_KEY", "ci-test-secret-key-must-be-at-least-32-chars-long")
    monkeypatch.setenv("SKIP_STARTUP_INDEXING", "true")
    monkeypatch.setenv("ENVIRONMENT", "test")
    monkeypatch.setenv("DISABLE_RATE_LIMIT", "true")

    from app.config import get_settings
    from app.rate_limit import limiter

    get_settings.cache_clear()
    limiter.enabled = False

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)

    with Session() as db:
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
        doc_id = str(uuid.uuid4())
        db.add(
            DocumentTable(
                id=doc_id,
                filename="owned-by-a.md",
                document_type="markdown",
                uploaded_at=datetime.utcnow(),
                size_bytes=10,
                status="uploaded",
                user_id=user_a.id,
            )
        )
        db.add(
            AnalysisTable(
                id=analysis_id,
                document_id=doc_id,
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
            "document": doc_id,
            "a_email": user_a.email,
            "b_email": user_b.email,
            "a_id": user_a.id,
            "b_id": user_b.id,
        }

    def _override_db():
        db = Session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_db
    with TestClient(app) as c:
        yield c, ids, Session
    app.dependency_overrides.clear()
    get_settings.cache_clear()
    engine.dispose()


def _login(client: TestClient, email: str) -> None:
    r = client.post("/api/auth/login", json={"email": email, "password": "SecurePass123!"})
    assert r.status_code == 200, r.text


def test_owner_can_read_analysis(tenancy_client):
    c, ids, _ = tenancy_client
    _login(c, ids["a_email"])
    r = c.get(f"/api/analysis/analyze/{ids['analysis']}")
    assert r.status_code == 200


def test_other_user_cannot_read_analysis(tenancy_client):
    c, ids, _ = tenancy_client
    _login(c, ids["b_email"])
    r = c.get(f"/api/analysis/analyze/{ids['analysis']}")
    assert r.status_code == 404


def test_other_user_cannot_delete_analysis(tenancy_client):
    c, ids, _ = tenancy_client
    _login(c, ids["b_email"])
    r = c.delete(f"/api/analysis/analyses/{ids['analysis']}")
    assert r.status_code == 404


def test_other_user_cannot_read_document(tenancy_client):
    c, ids, _ = tenancy_client
    _login(c, ids["b_email"])
    r = c.get(f"/api/documents/{ids['document']}")
    assert r.status_code == 404


def test_other_user_cannot_delete_document(tenancy_client):
    c, ids, _ = tenancy_client
    _login(c, ids["b_email"])
    r = c.delete(f"/api/documents/{ids['document']}")
    assert r.status_code == 404


def test_owner_sees_document_in_indexed_list(tenancy_client):
    c, ids, _ = tenancy_client
    _login(c, ids["a_email"])
    r = c.get("/api/documents/indexed")
    assert r.status_code == 200, r.text
    body = r.json()
    doc_ids = [d["id"] for d in body.get("documents", [])]
    assert ids["document"] in doc_ids


def test_other_user_does_not_see_document_in_indexed_list(tenancy_client):
    c, ids, _ = tenancy_client
    _login(c, ids["b_email"])
    r = c.get("/api/documents/indexed")
    assert r.status_code == 200, r.text
    body = r.json()
    doc_ids = [d["id"] for d in body.get("documents", [])]
    assert ids["document"] not in doc_ids
