"""Initial schema for Dellivery NDR Rescue.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-22
"""

from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "0001_initial_schema"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create core tables."""
    op.create_table(
        "shipments",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("awb", sa.String(64), nullable=False, unique=True),
        sa.Column("brand", sa.String(128), nullable=False),
        sa.Column("payment_mode", sa.String(32), nullable=False, server_default="COD"),
        sa.Column("cod_amount", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("tms_status", sa.String(64), nullable=False, server_default="ndr_open"),
        sa.Column("city", sa.String(128), nullable=True),
        sa.Column("pincode", sa.String(16), nullable=True),
        sa.Column("customer_hash", sa.String(64), nullable=True),
        sa.Column("items_summary", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_shipments_awb", "shipments", ["awb"], unique=True)
    op.create_index("ix_shipments_brand", "shipments", ["brand"])
    op.create_index("ix_shipments_tms_status", "shipments", ["tms_status"])
    op.create_index("ix_shipments_customer_hash", "shipments", ["customer_hash"])

    op.create_table(
        "ndr_events",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("ndr_id", sa.String(64), nullable=False, unique=True),
        sa.Column(
            "awb",
            sa.String(64),
            sa.ForeignKey("shipments.awb", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("reason_code", sa.String(64), nullable=False),
        sa.Column("courier_remark", sa.Text(), nullable=True),
        sa.Column("attempt_no", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("attempted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default="open"),
        sa.Column("raw_metadata", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_ndr_events_ndr_id", "ndr_events", ["ndr_id"], unique=True)
    op.create_index("ix_ndr_events_awb", "ndr_events", ["awb"])
    op.create_index("ix_ndr_events_reason_code", "ndr_events", ["reason_code"])
    op.create_index("ix_ndr_events_status", "ndr_events", ["status"])

    op.create_table(
        "conversations",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "awb",
            sa.String(64),
            sa.ForeignKey("shipments.awb", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("ndr_id", sa.String(64), nullable=True),
        sa.Column("state", sa.String(48), nullable=False, server_default="created"),
        sa.Column("language", sa.String(24), nullable=False, server_default="en"),
        sa.Column("owner", sa.String(24), nullable=False, server_default="agent"),
        sa.Column("outcome", sa.String(64), nullable=True),
        sa.Column("collected_data", sa.JSON(), nullable=True),
        sa.Column("tms_api_key_ref", sa.Text(), nullable=True),
        sa.Column("contacted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("prompt_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("completion_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("estimated_cost_inr", sa.Float(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_conversations_awb", "conversations", ["awb"])
    op.create_index("ix_conversations_ndr_id", "conversations", ["ndr_id"])
    op.create_index("ix_conversations_state", "conversations", ["state"])
    op.create_index("ix_conversations_language", "conversations", ["language"])
    op.create_index("ix_conversations_owner", "conversations", ["owner"])
    op.create_index("ix_conversations_outcome", "conversations", ["outcome"])

    op.create_table(
        "messages",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "conversation_id",
            sa.String(36),
            sa.ForeignKey("conversations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("direction", sa.String(16), nullable=False),
        sa.Column("sender", sa.String(16), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("redacted_content", sa.Text(), nullable=True),
        sa.Column("turn_idempotency_key", sa.String(128), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_messages_conversation_id", "messages", ["conversation_id"])
    op.create_index("ix_messages_turn_idempotency_key", "messages", ["turn_idempotency_key"])

    op.create_table(
        "action_operations",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("idempotency_key", sa.String(128), nullable=False, unique=True),
        sa.Column(
            "conversation_id",
            sa.String(36),
            sa.ForeignKey("conversations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("awb", sa.String(64), nullable=False),
        sa.Column("action_type", sa.String(48), nullable=False),
        sa.Column("payload_fingerprint", sa.String(128), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="pending"),
        sa.Column("attempt_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("tms_reference", sa.String(128), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_action_operations_idempotency_key", "action_operations", ["idempotency_key"], unique=True
    )
    op.create_index("ix_action_operations_conversation_id", "action_operations", ["conversation_id"])
    op.create_index("ix_action_operations_awb", "action_operations", ["awb"])
    op.create_index("ix_action_operations_status", "action_operations", ["status"])

    op.create_table(
        "reminders",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "conversation_id",
            sa.String(36),
            sa.ForeignKey("conversations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(24), nullable=False, server_default="scheduled"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("conversation_id", name="uq_reminders_conversation_id"),
    )
    op.create_index("ix_reminders_conversation_id", "reminders", ["conversation_id"])
    op.create_index("ix_reminders_scheduled_at", "reminders", ["scheduled_at"])
    op.create_index("ix_reminders_status", "reminders", ["status"])

    op.create_table(
        "timeline_events",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "awb",
            sa.String(64),
            sa.ForeignKey("shipments.awb", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("conversation_id", sa.String(36), nullable=True),
        sa.Column("event_type", sa.String(64), nullable=False),
        sa.Column("actor", sa.String(32), nullable=False, server_default="system"),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("details", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_timeline_events_awb", "timeline_events", ["awb"])
    op.create_index("ix_timeline_events_conversation_id", "timeline_events", ["conversation_id"])
    op.create_index("ix_timeline_events_event_type", "timeline_events", ["event_type"])
    op.create_index("ix_timeline_events_created_at", "timeline_events", ["created_at"])

    op.create_table(
        "brand_configs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("brand_name", sa.String(128), nullable=False, unique=True),
        sa.Column("tone", sa.String(64), nullable=False, server_default="polite_helpful"),
        sa.Column("allowed_actions", sa.JSON(), nullable=False),
        sa.Column("enabled_languages", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_brand_configs_brand_name", "brand_configs", ["brand_name"], unique=True)

    op.create_table(
        "customer_preferences",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("customer_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("opted_out", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("opted_out_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("preferred_language", sa.String(24), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_customer_preferences_customer_hash", "customer_preferences", ["customer_hash"], unique=True
    )
    op.create_index("ix_customer_preferences_opted_out", "customer_preferences", ["opted_out"])


def downgrade() -> None:
    """Drop core tables."""
    op.drop_table("customer_preferences")
    op.drop_table("brand_configs")
    op.drop_table("timeline_events")
    op.drop_table("reminders")
    op.drop_table("action_operations")
    op.drop_table("messages")
    op.drop_table("conversations")
    op.drop_table("ndr_events")
    op.drop_table("shipments")
