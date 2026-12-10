"""Add persistent usage_quota_events table for cross-restart AI and registration limits.

Revision ID: 0003_add_usage_quota_events
Revises: 0002_add_composite_indexes
Create Date: 2026-12-10

"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0003_add_usage_quota_events"
down_revision: Union[str, Sequence[str], None] = "0002_add_composite_indexes"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "usage_quota_events",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("scope", sa.String(length=32), nullable=False),
        sa.Column("actor_key", sa.String(length=128), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_quota_scope_actor_created",
        "usage_quota_events",
        ["scope", "actor_key", "created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_quota_scope_actor_created", table_name="usage_quota_events")
    op.drop_table("usage_quota_events")

