"""Document ownership helpers (SQL catalog is the tenancy source of truth)."""

from __future__ import annotations

from typing import Optional

from fastapi import HTTPException
from sqlalchemy.orm import Session


def get_document_owner_id(db: Session, document_id: str) -> Optional[str]:
    """Return documents.user_id when a catalog row exists, else None."""
    from app.database import DocumentTable

    row = db.query(DocumentTable).filter(DocumentTable.id == document_id).first()
    if row is None:
        return None
    return row.user_id


def user_can_access_document(
    *,
    owner_id: Optional[str],
    user_id: str,
    is_superuser: bool = False,
    require_catalog_row: bool = False,
    catalog_missing: bool = False,
) -> bool:
    """Return True when ``user_id`` may read/mutate the document.

    - Superusers may access any document.
    - Tenants may only access documents they own.
    - Legacy rows with null ``user_id`` are superuser-only.
    - When ``require_catalog_row`` and the SQL row is missing, deny tenants
      (prevents IDOR against Pinecone-only vectors without an owner).
    """
    if is_superuser:
        return True
    if catalog_missing and require_catalog_row:
        return False
    if not owner_id:
        return False
    return owner_id == str(user_id)


def assert_document_access(
    db: Session,
    document_id: str,
    *,
    user_id: str,
    is_superuser: bool = False,
    require_catalog_row: bool = True,
) -> None:
    """Raise HTTP 404 when the caller cannot access ``document_id``."""
    from app.database import DocumentTable

    row = db.query(DocumentTable).filter(DocumentTable.id == document_id).first()
    catalog_missing = row is None
    owner_id = None if catalog_missing else row.user_id
    if not user_can_access_document(
        owner_id=owner_id,
        user_id=user_id,
        is_superuser=is_superuser,
        require_catalog_row=require_catalog_row,
        catalog_missing=catalog_missing,
    ):
        raise HTTPException(status_code=404, detail="Document not found")
