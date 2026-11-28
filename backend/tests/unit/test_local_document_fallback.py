"""Coverage for the explicit development-only local document fallback."""

import pytest

from app.config import get_settings, validate_production_settings
from app.services import document_service as document_service_module
from app.services.document_service import DocumentService


class DisabledVectorService:
    enabled = False


@pytest.mark.asyncio
async def test_local_fallback_persists_and_reads_uploaded_content(test_db, monkeypatch):
    monkeypatch.setattr(
        document_service_module, "VectorService", lambda: DisabledVectorService()
    )
    service = DocumentService(test_db, user_id="demo-user")
    monkeypatch.setattr(service, "_local_fallback_enabled", lambda: True)

    created = await service.create_document(
        id="demo-document-1",
        filename="synthetic-design.md",
        document_type="markdown",
        file_size_bytes=25,
        content="# Synthetic design\nNo secrets.",
        user_id="demo-user",
    )

    assert created.content == "# Synthetic design\nNo secrets."
    fetched = await service.get_document("demo-document-1")
    assert fetched is not None
    assert fetched.filename == "synthetic-design.md"
    assert await service.get_document_content("demo-document-1") == "# Synthetic design\nNo secrets."
    assert [doc.id for doc in await service.list_documents()] == ["demo-document-1"]


@pytest.mark.asyncio
async def test_local_fallback_remains_opt_in(test_db, monkeypatch):
    monkeypatch.setattr(
        document_service_module, "VectorService", lambda: DisabledVectorService()
    )
    service = DocumentService(test_db, user_id="demo-user")
    monkeypatch.setattr(service, "_local_fallback_enabled", lambda: False)

    with pytest.raises(RuntimeError, match="Pinecone vector service is required"):
        await service.create_document(
            id="no-fallback-document",
            filename="synthetic-design.md",
            document_type="markdown",
            file_size_bytes=1,
            content="x",
            user_id="demo-user",
        )


def test_local_fallback_is_rejected_in_production(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("DEBUG", "false")
    monkeypatch.setenv("ENABLE_LOCAL_DOCUMENT_FALLBACK", "true")
    get_settings.cache_clear()
    try:
        with pytest.raises(RuntimeError, match="development-only"):
            validate_production_settings()
    finally:
        get_settings.cache_clear()
