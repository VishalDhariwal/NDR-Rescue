"""Add bounded conversation memory and HITL escalation fields.

Revision ID: 0002_conversation_memory_hitl
Revises: 0001_initial_schema
Create Date: 2026-12-26
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0002_conversation_memory_hitl"
down_revision: Union[str, Sequence[str], None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add memory and HITL columns to conversations."""
    op.add_column("conversations", sa.Column("context_summary", sa.Text(), nullable=True))
    op.add_column(
        "conversations",
        sa.Column("turn_count", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "conversations",
        sa.Column("clarify_count", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "conversations",
        sa.Column("guardrail_block_count", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "conversations",
        sa.Column("escalation_reason", sa.String(128), nullable=True),
    )


def downgrade() -> None:
    """Remove memory and HITL columns from conversations."""
    op.drop_column("conversations", "escalation_reason")
    op.drop_column("conversations", "guardrail_block_count")
    op.drop_column("conversations", "clarify_count")
    op.drop_column("conversations", "turn_count")
    op.drop_column("conversations", "context_summary")
