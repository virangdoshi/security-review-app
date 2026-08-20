"""Baseline schema — mirrors current SQLAlchemy metadata (analyses.user_id, users.token_version, etc.).

Fresh databases: create_all via init_db still works in dev; this revision stamps
prod/staging and applies additive columns when upgrading from older DBs.
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20260422_baseline"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    def has_table(name: str) -> bool:
        return name in inspector.get_table_names()

    def has_column(table: str, column: str) -> bool:
        if not has_table(table):
            return False
        return column in {c["name"] for c in inspector.get_columns(table)}

    # Additive columns for existing deployments (create_all handles greenfield).
    if has_table("analyses") and not has_column("analyses", "user_id"):
        op.add_column("analyses", sa.Column("user_id", sa.String(36), nullable=True))
        op.create_index("ix_analyses_user_id", "analyses", ["user_id"])

    if has_table("users") and not has_column("users", "token_version"):
        op.add_column(
            "users",
            sa.Column("token_version", sa.Integer(), nullable=False, server_default="0"),
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    def has_column(table: str, column: str) -> bool:
        if table not in inspector.get_table_names():
            return False
        return column in {c["name"] for c in inspector.get_columns(table)}

    if has_column("users", "token_version"):
        op.drop_column("users", "token_version")
    if has_column("analyses", "user_id"):
        try:
            op.drop_index("ix_analyses_user_id", table_name="analyses")
        except Exception:
            pass
        op.drop_column("analyses", "user_id")
