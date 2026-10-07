"""Unit tests for owner-scoped export download resolution."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi import HTTPException


@pytest.mark.unit
def test_resolve_export_owner_ok(tmp_path, monkeypatch):
    from app.config import get_settings
    from app.routers import export as export_router

    get_settings.cache_clear()
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path))
    get_settings.cache_clear()

    user_id = "user-a"
    file_id = "export123"
    dest = tmp_path / "exports" / user_id
    dest.mkdir(parents=True)
    payload = dest / f"{file_id}.pdf"
    payload.write_bytes(b"%PDF-1.4")
    meta = {
        "file_path": str(payload),
        "format": "pdf",
        "analysis_id": "a1",
        "user_id": user_id,
    }
    (dest / f"{file_id}.meta.json").write_text(json.dumps(meta), encoding="utf-8")

    resolved = export_router._resolve_export(user_id, file_id)
    assert resolved["user_id"] == user_id
    assert Path(resolved["file_path"]).is_file()
    get_settings.cache_clear()


@pytest.mark.unit
def test_resolve_export_denies_other_user(tmp_path, monkeypatch):
    from app.config import get_settings
    from app.routers import export as export_router

    get_settings.cache_clear()
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path))
    get_settings.cache_clear()

    owner = "user-a"
    file_id = "export456"
    dest = tmp_path / "exports" / owner
    dest.mkdir(parents=True)
    payload = dest / f"{file_id}.pdf"
    payload.write_bytes(b"%PDF-1.4")
    meta = {
        "file_path": str(payload),
        "format": "pdf",
        "analysis_id": "a1",
        "user_id": owner,
    }
    (dest / f"{file_id}.meta.json").write_text(json.dumps(meta), encoding="utf-8")

    with pytest.raises(HTTPException) as exc:
        export_router._resolve_export("user-b", file_id)
    assert exc.value.status_code == 404
    get_settings.cache_clear()


@pytest.mark.unit
def test_resolve_export_rejects_path_traversal(tmp_path, monkeypatch):
    from app.config import get_settings
    from app.routers import export as export_router

    get_settings.cache_clear()
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path))
    get_settings.cache_clear()

    with pytest.raises(HTTPException) as exc:
        export_router._resolve_export("user-a", "../escape")
    assert exc.value.status_code == 404
    get_settings.cache_clear()
