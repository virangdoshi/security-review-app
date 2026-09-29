"""Additive migration: documents.user_id for document tenancy."""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20260929_documents_user_id"
down_revision: Union[str, None] = "20260422_audit_logs"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "documents" not in inspector.get_table_names():
        return
    existing = {c["name"] for c in inspector.get_columns("documents")}
    if "user_id" not in existing:
        op.add_column("documents", sa.Column("user_id", sa.String(36), nullable=True))
        op.create_index("ix_documents_user_id", "documents", ["user_id"])


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "documents" not in inspector.get_table_names():
        return
    existing = {c["name"] for c in inspector.get_columns("documents")}
    if "user_id" in existing:
        try:
            op.drop_index("ix_documents_user_id", table_name="documents")
        except Exception:
            pass
        op.drop_column("documents", "user_id")
