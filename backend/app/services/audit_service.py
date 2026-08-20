"""Append-only audit logging for sensitive events."""

from __future__ import annotations

import logging
import uuid
from datetime import datetime
from typing import Any, Optional

from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)


def record_audit(
    db: Session,
    *,
    action: str,
    actor_user_id: Optional[str] = None,
    resource_type: Optional[str] = None,
    resource_id: Optional[str] = None,
    detail: Optional[dict[str, Any]] = None,
    ip: Optional[str] = None,
) -> None:
    """Persist an audit row; never raise to callers (best-effort)."""
    try:
        from app.database import AuditLogTable

        row = AuditLogTable(
            id=str(uuid.uuid4()),
            action=action,
            actor_user_id=actor_user_id,
            resource_type=resource_type,
            resource_id=resource_id,
            detail=detail or {},
            ip_address=ip,
            created_at=datetime.utcnow(),
        )
        db.add(row)
        db.commit()
    except Exception as exc:
        logger.warning("audit log write failed: %s", exc)
        try:
            db.rollback()
        except Exception:
            pass


def list_audit(
    db: Session,
    *,
    limit: int = 100,
    offset: int = 0,
    action: Optional[str] = None,
) -> list:
    from app.database import AuditLogTable

    q = db.query(AuditLogTable).order_by(AuditLogTable.created_at.desc())
    if action:
        q = q.filter(AuditLogTable.action == action)
    return q.offset(offset).limit(limit).all()
