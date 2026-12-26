"""SQLAlchemy ORM models for Dellivery NDR Rescue."""

from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def utcnow() -> datetime:
    """Return timezone-aware UTC timestamp."""
    return datetime.now(UTC)


def new_uuid() -> str:
    """Generate a UUID4 string."""
    return str(uuid4())


class Shipment(Base):
    """Shipment and latest known TMS state."""

    __tablename__ = "shipments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    awb: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    brand: Mapped[str] = mapped_column(String(128), index=True)
    payment_mode: Mapped[str] = mapped_column(String(32), default="COD")
    cod_amount: Mapped[int] = mapped_column(Integer, default=0)
    tms_status: Mapped[str] = mapped_column(String(64), default="ndr_open", index=True)
    city: Mapped[str | None] = mapped_column(String(128), nullable=True)
    pincode: Mapped[str | None] = mapped_column(String(16), nullable=True)
    customer_hash: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    items_summary: Mapped[list[dict[str, Any]] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    ndr_events: Mapped[list["NDREvent"]] = relationship(back_populates="shipment")
    conversations: Mapped[list["Conversation"]] = relationship(back_populates="shipment")
    timeline_events: Mapped[list["TimelineEvent"]] = relationship(back_populates="shipment")


class NDREvent(Base):
    """Non-delivery report event ingested from TMS."""

    __tablename__ = "ndr_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    ndr_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    awb: Mapped[str] = mapped_column(
        String(64), ForeignKey("shipments.awb", ondelete="CASCADE"), index=True
    )
    reason_code: Mapped[str] = mapped_column(String(64), index=True)
    courier_remark: Mapped[str | None] = mapped_column(Text, nullable=True)
    attempt_no: Mapped[int] = mapped_column(Integer, default=1)
    attempted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="open", index=True)
    raw_metadata: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    shipment: Mapped["Shipment"] = relationship(back_populates="ndr_events")


class Conversation(Base):
    """Customer conversation state, ownership, outcome, and cost tracking."""

    __tablename__ = "conversations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    awb: Mapped[str] = mapped_column(
        String(64), ForeignKey("shipments.awb", ondelete="CASCADE"), index=True
    )
    ndr_id: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    state: Mapped[str] = mapped_column(String(48), default="created", index=True)
    language: Mapped[str] = mapped_column(String(24), default="en", index=True)
    owner: Mapped[str] = mapped_column(String(24), default="agent", index=True)
    outcome: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    collected_data: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    context_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    turn_count: Mapped[int] = mapped_column(Integer, default=0)
    clarify_count: Mapped[int] = mapped_column(Integer, default=0)
    guardrail_block_count: Mapped[int] = mapped_column(Integer, default=0)
    escalation_reason: Mapped[str | None] = mapped_column(String(128), nullable=True)
    # Protected backend reference to tenant TMS key (never exposed to browser/LLM/logs)
    tms_api_key_ref: Mapped[str | None] = mapped_column(Text, nullable=True)
    contacted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    prompt_tokens: Mapped[int] = mapped_column(Integer, default=0)
    completion_tokens: Mapped[int] = mapped_column(Integer, default=0)
    estimated_cost_inr: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    shipment: Mapped["Shipment"] = relationship(back_populates="conversations")
    messages: Mapped[list["Message"]] = relationship(
        back_populates="conversation", order_by="Message.created_at"
    )
    action_operations: Mapped[list["ActionOperation"]] = relationship(back_populates="conversation")


class Message(Base):
    """Inbound and outbound chat messages."""

    __tablename__ = "messages"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    conversation_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("conversations.id", ondelete="CASCADE"), index=True
    )
    direction: Mapped[str] = mapped_column(String(16))  # inbound | outbound
    sender: Mapped[str] = mapped_column(String(16))  # customer | agent | human
    content: Mapped[str] = mapped_column(Text)
    redacted_content: Mapped[str | None] = mapped_column(Text, nullable=True)
    turn_idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    conversation: Mapped["Conversation"] = relationship(back_populates="messages")


class ActionOperation(Base):
    """Durable record of TMS write operations and reconciliation state."""

    __tablename__ = "action_operations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    conversation_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("conversations.id", ondelete="CASCADE"), index=True
    )
    awb: Mapped[str] = mapped_column(String(64), index=True)
    action_type: Mapped[str] = mapped_column(String(48))
    payload_fingerprint: Mapped[str] = mapped_column(String(128))
    payload: Mapped[dict[str, Any]] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(
        String(32), default="pending", index=True
    )  # pending | sent | verified | ambiguous | failed
    attempt_count: Mapped[int] = mapped_column(Integer, default=0)
    tms_reference: Mapped[str | None] = mapped_column(String(128), nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    conversation: Mapped["Conversation"] = relationship(back_populates="action_operations")


class Reminder(Base):
    """One-time reminder scheduling and deduplication per conversation."""

    __tablename__ = "reminders"
    __table_args__ = (UniqueConstraint("conversation_id", name="uq_reminders_conversation_id"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    conversation_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("conversations.id", ondelete="CASCADE"), index=True
    )
    scheduled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(
        String(24), default="scheduled", index=True
    )  # scheduled | claimed | sent | cancelled
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class TimelineEvent(Base):
    """Per-shipment chronological audit trail."""

    __tablename__ = "timeline_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    awb: Mapped[str] = mapped_column(
        String(64), ForeignKey("shipments.awb", ondelete="CASCADE"), index=True
    )
    conversation_id: Mapped[str | None] = mapped_column(String(36), index=True, nullable=True)
    event_type: Mapped[str] = mapped_column(String(64), index=True)
    actor: Mapped[str] = mapped_column(String(32), default="system")
    summary: Mapped[str] = mapped_column(Text)
    details: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)

    shipment: Mapped["Shipment"] = relationship(back_populates="timeline_events")


class BrandConfig(Base):
    """Per-brand configuration for tone, allowed actions, and languages."""

    __tablename__ = "brand_configs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    brand_name: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    tone: Mapped[str] = mapped_column(String(64), default="polite_helpful")
    allowed_actions: Mapped[list[str]] = mapped_column(
        JSON,
        default=lambda: ["reattempt", "address_update", "prepaid", "rto"],
    )
    enabled_languages: Mapped[list[str]] = mapped_column(
        JSON,
        default=lambda: ["en", "hi", "hinglish", "ta"],
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class CustomerPreference(Base):
    """Customer-level opt-out and language preferences keyed by customer hash."""

    __tablename__ = "customer_preferences"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    customer_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    opted_out: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    opted_out_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    preferred_language: Mapped[str | None] = mapped_column(String(24), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )
