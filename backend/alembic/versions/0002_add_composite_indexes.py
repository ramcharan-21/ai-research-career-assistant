"""Add composite indexes for user-scoped history and dashboard queries.

Revision ID: 0002_add_composite_indexes
Revises: 0001_initial_schema
Create Date: 2026-12-10

"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op

revision: str = "0002_add_composite_indexes"
down_revision: Union[str, Sequence[str], None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_index(
        "ix_conversations_user_updated",
        "conversations",
        ["user_id", "updated_at"],
        unique=False,
    )
    op.create_index(
        "ix_messages_conv_created",
        "messages",
        ["conversation_id", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_reports_user_created",
        "resume_analysis_reports",
        ["user_id", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_interviews_user_created",
        "interview_sessions",
        ["user_id", "created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_interviews_user_created", table_name="interview_sessions")
    op.drop_index("ix_reports_user_created", table_name="resume_analysis_reports")
    op.drop_index("ix_messages_conv_created", table_name="messages")
    op.drop_index("ix_conversations_user_updated", table_name="conversations")

