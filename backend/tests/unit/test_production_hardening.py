"""Regression tests for production-hardening fixes."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from fastapi import HTTPException

from app.database import AnalysisTable
from app.models import AnalysisResponse, Finding, GapAnalysis
from app.routers import analysis as analysis_router
from app.services.analysis_service import AnalysisService
from app.services.refresh_tokens import rotate_refresh_token
from app.services.task_queue import enqueue


@pytest.mark.unit
def test_mark_analysis_failed_does_not_overwrite_completed(test_db):
    """Timeout/stuck CAS must not clobber a completed analysis."""
    row = AnalysisTable(
        id="a-completed",
        document_id="doc-1",
        timestamp=datetime.utcnow() - timedelta(minutes=5),
        status="completed",
        findings=[{"id": "f1", "title": "ok"}],
        summary={"executive_summary": "done"},
        confidence_score=0.9,
        user_id="user-1",
    )
    test_db.add(row)
    test_db.commit()

    updated = analysis_router._mark_analysis_failed_if_in_flight(
        test_db,
        "a-completed",
        summary={"executive_summary": "timeout"},
        findings=[{"error": "timeout"}],
        metadata_updates={"error_type": "timeout_error"},
        duration_seconds=60.0,
    )
    assert updated is False
    test_db.expire_all()
    persisted = test_db.query(AnalysisTable).filter(AnalysisTable.id == "a-completed").one()
    assert persisted.status == "completed"
    assert persisted.confidence_score == 0.9
    assert persisted.findings == [{"id": "f1", "title": "ok"}]


@pytest.mark.unit
def test_mark_analysis_failed_updates_processing(test_db):
    row = AnalysisTable(
        id="a-processing",
        document_id="doc-1",
        timestamp=datetime.utcnow() - timedelta(minutes=5),
        status="processing",
        findings=[],
        summary={},
        confidence_score=0.0,
        user_id="user-1",
    )
    test_db.add(row)
    test_db.commit()

    updated = analysis_router._mark_analysis_failed_if_in_flight(
        test_db,
        "a-processing",
        summary={"executive_summary": "timeout"},
        findings=[{"error": "timeout"}],
        metadata_updates={"error_type": "timeout_error"},
        duration_seconds=60.0,
    )
    assert updated is True
    test_db.expire_all()
    persisted = test_db.query(AnalysisTable).filter(AnalysisTable.id == "a-processing").one()
    assert persisted.status == "failed"
    assert persisted.analysis_metadata.get("error_type") == "timeout_error"


@pytest.mark.unit
def test_naive_utc_allows_mixed_aware_naive_subtraction():
    aware = datetime.now(timezone.utc)
    naive = datetime.utcnow()
    started = analysis_router._naive_utc(aware)
    ended = analysis_router._naive_utc(naive)
    assert (ended - started).total_seconds() is not None


@pytest.mark.unit
def test_assert_analysis_access_denies_null_owner_for_tenant():
    record = SimpleNamespace(user_id=None)
    user = SimpleNamespace(id="u1", is_superuser=False)
    with pytest.raises(HTTPException) as exc:
        analysis_router._assert_analysis_access(record, user)
    assert exc.value.status_code == 404


@pytest.mark.unit
def test_assert_analysis_access_allows_owner():
    record = SimpleNamespace(user_id="u1")
    user = SimpleNamespace(id="u1", is_superuser=False)
    analysis_router._assert_analysis_access(record, user)


@pytest.mark.unit
def test_assert_analysis_access_allows_superuser_for_null_owner():
    record = SimpleNamespace(user_id=None)
    user = SimpleNamespace(id="admin", is_superuser=True)
    analysis_router._assert_analysis_access(record, user)


@pytest.mark.unit
@pytest.mark.asyncio
async def test_fail_in_flight_skipped_in_production():
    with patch("app.config.is_production_like", return_value=True):
        with patch("app.routers.analysis.SessionLocal") as session_local:
            await analysis_router._fail_in_flight_analyses_after_restart()
            session_local.assert_not_called()


@pytest.mark.unit
@pytest.mark.asyncio
async def test_get_analysis_tolerates_corrupt_detailed_risks(test_db):
    row = AnalysisTable(
        id="a-corrupt",
        document_id="doc-1",
        timestamp=datetime.utcnow(),
        status="completed",
        findings=[],
        threats=[],
        components=[],
        detailed_risks=[{"not": "a valid risk"}],
        gap_analysis={"broken": True},
        summary={"executive_summary": "x"},
        confidence_score=0.5,
        user_id="user-1",
        analysis_metadata={"document_title": "Doc"},
    )
    test_db.add(row)
    test_db.commit()

    service = AnalysisService(test_db, user_id="user-1")
    result = await service.get_analysis("a-corrupt")
    assert result is not None
    assert result.detailed_risks == []
    assert result.gap_analysis.missing_information == []


@pytest.mark.unit
@pytest.mark.asyncio
async def test_save_analysis_does_not_regress_completed_to_pending(test_db):
    service = AnalysisService(test_db, user_id="user-1")
    completed = AnalysisResponse(
        analysis_id="a-status",
        document_id="doc-1",
        document_title="Doc",
        timestamp=datetime.utcnow(),
        status="completed",
        components=[],
        threats=[],
        findings=[],
        detailed_risks=[],
        gap_analysis=GapAnalysis(
            missing_information=[], unclear_requirements=[], security_gaps=[]
        ),
        summary={"executive_summary": "done"},
        confidence_score=1.0,
        analysis_metadata={},
        raw_llm_output="",
    )
    await service._save_analysis(completed)

    stale_pending = completed.model_copy(update={"status": "pending", "confidence_score": 0.0})
    await service._save_analysis(stale_pending)

    failed_overwrite = completed.model_copy(
        update={
            "status": "failed",
            "confidence_score": 0.0,
            "summary": {"executive_summary": "should not win"},
        }
    )
    await service._save_analysis(failed_overwrite)

    test_db.expire_all()
    row = test_db.query(AnalysisTable).filter(AnalysisTable.id == "a-status").one()
    assert row.status == "completed"
    assert row.confidence_score == 1.0
    assert row.summary.get("executive_summary") == "done"


@pytest.mark.unit
def test_rotate_refresh_token_atomic_consume():
    class FakeRedis:
        def __init__(self):
            self.store = {}

        def getdel(self, key):
            return self.store.pop(key, None)

        def setex(self, key, ttl, value):
            self.store[key] = value

    fake = FakeRedis()
    old = "old-token-value"
    fake.store[f"refresh:{old}"] = "user-1"

    with patch("app.services.refresh_tokens._redis", return_value=fake):
        with patch("app.config.get_settings") as gs:
            gs.return_value = SimpleNamespace(
                refresh_token_expire_days=14,
                enable_refresh_tokens=True,
            )
            new = rotate_refresh_token(old, "user-1")
            assert new is not None
            assert f"refresh:{old}" not in fake.store
            assert fake.store[f"refresh:{new}"] == "user-1"
            assert rotate_refresh_token(old, "user-1") is None


@pytest.mark.unit
@pytest.mark.asyncio
async def test_enqueue_retains_strong_task_ref():
    started = asyncio.Event()
    finished = asyncio.Event()

    async def _job():
        started.set()
        await asyncio.sleep(0.05)
        finished.set()

    enqueue(lambda: _job(), name="unit-test-task")
    from app.services import task_queue

    assert len(task_queue._BACKGROUND_TASKS) >= 1
    await asyncio.wait_for(started.wait(), timeout=1.0)
    await asyncio.wait_for(finished.wait(), timeout=1.0)
    await asyncio.sleep(0)
    assert len(task_queue._BACKGROUND_TASKS) == 0


@pytest.mark.unit
@pytest.mark.asyncio
async def test_error_response_persists_as_analysis_response(test_db):
    service = AnalysisService(test_db, user_id="user-1")
    row = AnalysisTable(
        id="a-err",
        document_id="doc-1",
        timestamp=datetime.utcnow(),
        status="processing",
        findings=[],
        user_id="user-1",
    )
    test_db.add(row)
    test_db.commit()

    error_finding = Finding(
        id="analysis-error",
        title="Analysis Error",
        description="Analysis failed: boom",
        severity="high",
        priority="P1",
        source_type="internal_mandatory",
        recommendation="retry",
    )
    err = AnalysisResponse(
        analysis_id="a-err",
        document_id="doc-1",
        document_title="Document doc-1",
        timestamp=datetime.utcnow(),
        status="failed",
        components=[],
        threats=[],
        findings=[error_finding],
        detailed_risks=[],
        gap_analysis=GapAnalysis(
            missing_information=[],
            unclear_requirements=[],
            security_gaps=["Analysis error: boom"],
        ),
        summary={"executive_summary": "Analysis failed due to: boom"},
        confidence_score=0.0,
        analysis_metadata={"error_details": "boom"},
        raw_llm_output="",
    )
    await service._save_analysis(err)

    test_db.expire_all()
    persisted = test_db.query(AnalysisTable).filter(AnalysisTable.id == "a-err").one()
    assert persisted.status == "failed"
    assert persisted.analysis_metadata.get("error_details") == "boom"


@pytest.mark.unit
@pytest.mark.asyncio
async def test_upload_rejects_missing_extension():
    from unittest.mock import AsyncMock, MagicMock

    from app.upload_validation import read_upload_bounded

    upload = MagicMock()
    upload.filename = "noext"
    upload.read = AsyncMock(return_value=b"")
    with pytest.raises(HTTPException) as exc:
        await read_upload_bounded(upload)
    assert exc.value.status_code == 400


@pytest.mark.unit
def test_production_settings_reject_sqlite(monkeypatch):
    from app.config import get_settings, validate_production_settings
    from cryptography.fernet import Fernet

    get_settings.cache_clear()
    key = Fernet.generate_key().decode()
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("DEBUG", "false")
    monkeypatch.setenv("SECRET_KEY", "x" * 32)
    monkeypatch.setenv("FERNET_KEY", key)
    monkeypatch.setenv("DATABASE_URL", "sqlite:///./prod.db")
    monkeypatch.setenv("ENABLE_REFRESH_TOKENS", "false")
    monkeypatch.setenv("ENABLE_VIRUS_SCAN", "false")
    get_settings.cache_clear()
    with pytest.raises(RuntimeError, match="sqlite"):
        validate_production_settings()
    get_settings.cache_clear()
    monkeypatch.setenv("ENVIRONMENT", "test")


@pytest.mark.unit
def test_production_settings_reject_debug(monkeypatch):
    from app.config import get_settings, validate_production_settings
    from cryptography.fernet import Fernet

    get_settings.cache_clear()
    key = Fernet.generate_key().decode()
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("DEBUG", "true")
    monkeypatch.setenv("SECRET_KEY", "x" * 32)
    monkeypatch.setenv("FERNET_KEY", key)
    monkeypatch.setenv("DATABASE_URL", "postgresql://u:p@localhost/db")
    monkeypatch.setenv("ENABLE_REFRESH_TOKENS", "false")
    monkeypatch.setenv("ENABLE_VIRUS_SCAN", "false")
    get_settings.cache_clear()
    with pytest.raises(RuntimeError, match="DEBUG"):
        validate_production_settings()
    get_settings.cache_clear()
    monkeypatch.setenv("ENVIRONMENT", "test")
    monkeypatch.setenv("DEBUG", "false")


@pytest.mark.unit
def test_production_settings_reject_virus_scan_stub(monkeypatch):
    from app.config import get_settings, validate_production_settings
    from cryptography.fernet import Fernet

    get_settings.cache_clear()
    key = Fernet.generate_key().decode()
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("DEBUG", "false")
    monkeypatch.setenv("SECRET_KEY", "x" * 32)
    monkeypatch.setenv("FERNET_KEY", key)
    monkeypatch.setenv("DATABASE_URL", "postgresql://u:p@localhost/db")
    monkeypatch.setenv("ENABLE_REFRESH_TOKENS", "false")
    monkeypatch.setenv("ENABLE_VIRUS_SCAN", "true")
    get_settings.cache_clear()
    with pytest.raises(RuntimeError, match="ENABLE_VIRUS_SCAN"):
        validate_production_settings()
    get_settings.cache_clear()
    monkeypatch.setenv("ENVIRONMENT", "test")
    monkeypatch.setenv("ENABLE_VIRUS_SCAN", "false")


@pytest.mark.unit
@pytest.mark.asyncio
async def test_health_ready_returns_503_when_db_unhealthy(monkeypatch):
    from app import main as main_mod

    monkeypatch.setattr(
        "app.database.get_db_status",
        lambda: {"status": "unhealthy", "error": "down"},
    )
    with pytest.raises(HTTPException) as exc:
        await main_mod.health_check()
    assert exc.value.status_code == 503
    detail = exc.value.detail
    assert isinstance(detail, dict)
    assert detail.get("status") == "unhealthy"
    assert detail.get("checks", {}).get("database", {}).get("status") == "unhealthy"


@pytest.mark.unit
@pytest.mark.asyncio
async def test_metrics_scoped_to_current_user(test_db):
    from app.routers import metrics as metrics_router

    now = datetime.utcnow()
    test_db.add(
        AnalysisTable(
            id="m-mine",
            document_id="d1",
            timestamp=now,
            status="completed",
            findings=[{"severity": "high"}],
            confidence_score=0.8,
            user_id="user-a",
        )
    )
    test_db.add(
        AnalysisTable(
            id="m-other",
            document_id="d2",
            timestamp=now,
            status="completed",
            findings=[{"severity": "critical"}],
            confidence_score=0.9,
            user_id="user-b",
        )
    )
    test_db.commit()

    me = SimpleNamespace(id="user-a", is_superuser=False)
    result = await metrics_router.get_security_metrics(
        time_range="90d", db=test_db, current_user=me
    )
    assert result["total_analyses"] == 1
    assert result["high_findings"] == 1
    assert result["critical_findings"] == 0


@pytest.mark.unit
@pytest.mark.asyncio
async def test_prometheus_metrics_requires_token_in_production(monkeypatch):
    from unittest.mock import MagicMock

    from app.config import get_settings
    from app.prometheus_metrics import prometheus_metrics

    get_settings.cache_clear()
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("SECRET_KEY", "x" * 32)
    monkeypatch.setenv("FERNET_KEY", "alJZ5w8iWUWWP5aCYUzyZOGuMjucD1-SNKkKcXweGIA=")
    monkeypatch.setenv("DATABASE_URL", "postgresql://u:p@localhost/db")
    monkeypatch.delenv("METRICS_TOKEN", raising=False)
    get_settings.cache_clear()

    req = MagicMock()
    req.headers = {}
    with pytest.raises(HTTPException) as exc:
        await prometheus_metrics(req)
    assert exc.value.status_code == 404

    monkeypatch.setenv("METRICS_TOKEN", "scrape-secret")
    get_settings.cache_clear()
    req.headers = {"authorization": "Bearer scrape-secret"}
    response = await prometheus_metrics(req)
    assert response.status_code == 200
    assert b"http_requests_total" in response.body

    get_settings.cache_clear()
    monkeypatch.setenv("ENVIRONMENT", "test")
