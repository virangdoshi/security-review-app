"""Unit tests for document ownership helpers."""

from __future__ import annotations

from datetime import datetime

import pytest
from fastapi import HTTPException

from app.database import DocumentTable
from app.document_access import (
    assert_document_access,
    get_document_owner_id,
    user_can_access_document,
)


@pytest.mark.unit
def test_user_can_access_own_document():
    assert user_can_access_document(owner_id="u1", user_id="u1") is True


@pytest.mark.unit
def test_user_cannot_access_others_document():
    assert user_can_access_document(owner_id="u1", user_id="u2") is False


@pytest.mark.unit
def test_null_owner_denied_to_tenant():
    assert user_can_access_document(owner_id=None, user_id="u1") is False


@pytest.mark.unit
def test_superuser_can_access_null_owner():
    assert (
        user_can_access_document(owner_id=None, user_id="admin", is_superuser=True)
        is True
    )


@pytest.mark.unit
def test_missing_catalog_denied_when_required():
    assert (
        user_can_access_document(
            owner_id=None,
            user_id="u1",
            require_catalog_row=True,
            catalog_missing=True,
        )
        is False
    )


@pytest.mark.unit
def test_assert_document_access_owner(test_db):
    test_db.add(
        DocumentTable(
            id="doc-own",
            filename="a.md",
            document_type="markdown",
            uploaded_at=datetime.utcnow(),
            size_bytes=1,
            status="uploaded",
            user_id="u1",
        )
    )
    test_db.commit()
    assert get_document_owner_id(test_db, "doc-own") == "u1"
    assert_document_access(test_db, "doc-own", user_id="u1")


@pytest.mark.unit
def test_assert_document_access_denies_other(test_db):
    test_db.add(
        DocumentTable(
            id="doc-deny",
            filename="a.md",
            document_type="markdown",
            uploaded_at=datetime.utcnow(),
            size_bytes=1,
            status="uploaded",
            user_id="u1",
        )
    )
    test_db.commit()
    with pytest.raises(HTTPException) as exc:
        assert_document_access(test_db, "doc-deny", user_id="u2")
    assert exc.value.status_code == 404


@pytest.mark.unit
def test_assert_document_access_missing_catalog(test_db):
    with pytest.raises(HTTPException) as exc:
        assert_document_access(test_db, "missing-doc", user_id="u1")
    assert exc.value.status_code == 404
