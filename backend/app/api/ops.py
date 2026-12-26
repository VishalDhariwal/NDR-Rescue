"""Operations Console, Customer Web Chat, and TMS Webhook endpoints."""

from datetime import UTC, datetime
from statistics import median
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agent.pii import redact_for_logs
from app.config import get_settings
from app.db.models import (
    ActionOperation,
    BrandConfig,
    Conversation,
    Message,
    NDREvent,
    Shipment,
    TimelineEvent,
)
from app.db.session import get_db
from app.deps import get_tms_client
from app.services.brand_seed import seed_brand_configs
from app.services.conversation_orchestrator import (
    handle_customer_message,
    start_conversation,
)
from app.services.ndr_ingestion import ingest_ndr_event, poll_and_ingest_ndrs
from app.tms.client import TMSClient
from app.tms.exceptions import TMSError

router = APIRouter(prefix="/api", tags=["ops"])


class ChatMessageIn(BaseModel):
    text: str = Field(..., min_length=1)


class StartChatIn(BaseModel):
    tms_api_key: str | None = None


class BrandConfigPatch(BaseModel):
    tone: str | None = None
    allowed_actions: list[str] | None = None
    enabled_languages: list[str] | None = None


@router.get("/ops/metrics")
def get_ops_metrics(db: Session = Depends(get_db)) -> dict[str, Any]:
    """Return operational KPIs, separating scheduled re-attempts from confirmed deliveries."""
    shipments = db.scalars(select(Shipment)).all()
    conversations = db.scalars(select(Conversation)).all()
    total_ndrs = len(shipments)

    contacted = sum(1 for c in conversations if c.contacted_at is not None)
    resolved = sum(
        1
        for c in conversations
        if c.state in ("resolved", "opted_out", "closed_abusive", "closed_refused")
    )
    recovered_outcomes = {"reattempt", "address_update", "prepaid"}
    scheduled_reattempts = sum(1 for c in conversations if c.outcome in recovered_outcomes)
    confirmed_deliveries = sum(1 for s in shipments if s.tms_status.upper() == "DELIVERED")

    durations_min: list[float] = []
    for c in conversations:
        if c.resolved_at and c.created_at:
            delta = (c.resolved_at - c.created_at).total_seconds() / 60.0
            durations_min.append(max(0.0, delta))

    total_cost_inr = round(sum(c.estimated_cost_inr for c in conversations), 4)
    rescued_denom = max(scheduled_reattempts, 1)

    return {
        "total_shipments": total_ndrs,
        "contacted": contacted,
        "resolved": resolved,
        "scheduled_reattempts": scheduled_reattempts,
        "confirmed_deliveries": confirmed_deliveries,
        "rescued_pct": round((scheduled_reattempts / total_ndrs) * 100, 1) if total_ndrs else 0.0,
        "needs_human": sum(
            1 for c in conversations if c.owner == "human" or c.state == "needs_human"
        ),
        "median_time_to_resolve_min": round(median(durations_min), 1) if durations_min else 0.0,
        "avg_time_to_resolve_min": (
            round(sum(durations_min) / len(durations_min), 1) if durations_min else 0.0
        ),
        "total_cost_inr": total_cost_inr,
        "cost_per_rescued_inr": (
            round(total_cost_inr / rescued_denom, 4) if scheduled_reattempts else 0.0
        ),
    }


_RESOLVED_STATES = {"resolved", "opted_out", "closed_abusive", "closed_refused"}


@router.get("/ops/shipments")
def list_shipments(
    bucket: str | None = Query(default=None),
    reason_code: str | None = Query(default=None),
    brand: str | None = Query(default=None),
    tms_status: str | None = Query(default=None),
    conv_state: str | None = Query(default=None),
    owner: str | None = Query(default=None),
    search: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """List shipments with latest NDR and conversation summary (3 bulk queries, zero N+1)."""
    stmt = select(Shipment).order_by(Shipment.updated_at.desc())
    if brand:
        stmt = stmt.where(Shipment.brand == brand)
    if tms_status:
        stmt = stmt.where(Shipment.tms_status == tms_status)
    if search:
        stmt = stmt.where(Shipment.awb.ilike(f"%{search.strip()}%"))

    rows = db.scalars(stmt).all()
    if not rows:
        return {
            "items": [],
            "count": 0,
            "total": 0,
            "open_total": 0,
            "resolved_total": 0,
            "offset": offset,
            "limit": limit,
            "has_more": False,
        }

    awbs = [s.awb for s in rows]
    # Bulk fetch latest NDR event and latest conversation per AWB (avoids N+1 queries)
    ndr_by_awb: dict[str, NDREvent] = {}
    for ndr_row in db.scalars(
        select(NDREvent)
        .where(NDREvent.awb.in_(awbs))
        .order_by(NDREvent.created_at.asc())
    ).all():
        ndr_by_awb[ndr_row.awb] = ndr_row

    conv_by_awb: dict[str, Conversation] = {}
    for conv_row in db.scalars(
        select(Conversation)
        .where(Conversation.awb.in_(awbs))
        .order_by(Conversation.created_at.asc())
    ).all():
        conv_by_awb[conv_row.awb] = conv_row

    matched: list[dict[str, Any]] = []
    open_total = 0
    resolved_total = 0
    for s in rows:
        ndr = ndr_by_awb.get(s.awb)
        conv = conv_by_awb.get(s.awb)
        if reason_code and (ndr is None or ndr.reason_code != reason_code):
            continue
        if conv_state and (conv is None or conv.state != conv_state):
            continue
        if owner and (conv is None or conv.owner != owner):
            continue

        is_resolved = conv is not None and conv.state in _RESOLVED_STATES
        if is_resolved:
            resolved_total += 1
        else:
            open_total += 1

        if bucket == "open" and is_resolved:
            continue
        if bucket == "resolved" and not is_resolved:
            continue

        matched.append(
            {
                "awb": s.awb,
                "brand": s.brand,
                "payment_mode": s.payment_mode,
                "cod_amount": s.cod_amount,
                "tms_status": s.tms_status,
                "city": s.city,
                "pincode": s.pincode,
                "reason_code": ndr.reason_code if ndr else None,
                "courier_remark": ndr.courier_remark if ndr else None,
                "attempt_no": ndr.attempt_no if ndr else None,
                "conversation": (
                    {
                        "id": conv.id,
                        "state": conv.state,
                        "language": conv.language,
                        "owner": conv.owner,
                        "outcome": conv.outcome,
                        "escalation_reason": conv.escalation_reason,
                        "estimated_cost_inr": conv.estimated_cost_inr,
                    }
                    if conv
                    else None
                ),
            }
        )
    total = len(matched)
    page_items = matched[offset : offset + limit]
    return {
        "items": page_items,
        "count": len(page_items),
        "total": total,
        "open_total": open_total,
        "resolved_total": resolved_total,
        "offset": offset,
        "limit": limit,
        "has_more": (offset + len(page_items)) < total,
    }


@router.get("/ops/shipments/{awb}")
def get_shipment_detail(awb: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    """Return full shipment details, transcript, TMS operations, and timeline."""
    shipment = db.scalar(select(Shipment).where(Shipment.awb == awb))
    if shipment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shipment not found")

    ndr = db.scalar(
        select(NDREvent).where(NDREvent.awb == awb).order_by(NDREvent.created_at.desc())
    )
    conv = db.scalar(
        select(Conversation).where(Conversation.awb == awb).order_by(Conversation.created_at.desc())
    )
    messages = (
        db.scalars(
            select(Message)
            .where(Message.conversation_id == conv.id)
            .order_by(Message.created_at)
        ).all()
        if conv
        else []
    )
    operations = (
        db.scalars(
            select(ActionOperation)
            .where(ActionOperation.awb == awb)
            .order_by(ActionOperation.created_at)
        ).all()
    )
    timeline = db.scalars(
        select(TimelineEvent).where(TimelineEvent.awb == awb).order_by(TimelineEvent.created_at)
    ).all()

    return {
        "shipment": {
            "awb": shipment.awb,
            "brand": shipment.brand,
            "payment_mode": shipment.payment_mode,
            "cod_amount": shipment.cod_amount,
            "tms_status": shipment.tms_status,
            "city": shipment.city,
            "pincode": shipment.pincode,
            "items": shipment.items_summary,
        },
        "ndr": (
            {
                "ndr_id": ndr.ndr_id,
                "reason_code": ndr.reason_code,
                "courier_remark": ndr.courier_remark,
                "attempt_no": ndr.attempt_no,
                "attempted_at": ndr.attempted_at,
            }
            if ndr
            else None
        ),
        "conversation": (
            {
                "id": conv.id,
                "state": conv.state,
                "language": conv.language,
                "owner": conv.owner,
                "outcome": conv.outcome,
                "escalation_reason": conv.escalation_reason,
                "context_summary": conv.context_summary,
                "collected_data": conv.collected_data,
                "estimated_cost_inr": conv.estimated_cost_inr,
            }
            if conv
            else None
        ),
        "messages": [
            {
                "id": m.id,
                "direction": m.direction,
                "sender": m.sender,
                "text": m.content,
                "created_at": m.created_at,
            }
            for m in messages
        ],
        "operations": [
            {
                "id": op.id,
                "action_type": op.action_type,
                "status": op.status,
                "attempt_count": op.attempt_count,
                "tms_reference": op.tms_reference,
                "created_at": op.created_at,
            }
            for op in operations
        ],
        "timeline": [
            {
                "id": t.id,
                "event_type": t.event_type,
                "actor": t.actor,
                "summary": t.summary,
                "created_at": t.created_at,
            }
            for t in timeline
        ],
    }


@router.post("/ops/shipments/{awb}/start-chat")
def start_shipment_chat(
    awb: str,
    payload: StartChatIn | None = None,
    db: Session = Depends(get_db),
    tms_client: TMSClient = Depends(get_tms_client),
) -> dict[str, Any]:
    """Initiate or resume customer chat for an AWB from the Ops Console."""
    settings = get_settings()
    api_key = (payload.tms_api_key if payload else None) or settings.tms_api_key
    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="TMS_API_KEY is not configured",
        )
    try:
        conv = start_conversation(db, tms_client, api_key, awb=awb)
    except TMSError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc
    return {"conversation_id": conv.id, "state": conv.state}


@router.post("/ops/conversations/{conversation_id}/customer-message")
def post_customer_chat_message(
    conversation_id: str,
    payload: ChatMessageIn,
    db: Session = Depends(get_db),
    tms_client: TMSClient = Depends(get_tms_client),
) -> dict[str, Any]:
    """Send a customer message via the WhatsApp-style web chat UI."""
    try:
        replies = handle_customer_message(
            db, tms_client, conversation_id=conversation_id, text=payload.text
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return {"replies": replies}


@router.post("/ops/conversations/{conversation_id}/takeover")
def human_takeover(conversation_id: str, db: Session = Depends(get_db)) -> dict[str, str]:
    """Transfer conversation ownership to a human ops agent."""
    conv = db.scalar(select(Conversation).where(Conversation.id == conversation_id))
    if conv is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")
    conv.owner = "human"
    conv.updated_at = datetime.now(UTC)
    db.add(
        TimelineEvent(
            awb=conv.awb,
            conversation_id=conv.id,
            event_type="human_takeover",
            actor="human",
            summary="Human ops agent took over conversation",
        )
    )
    db.commit()
    return {"owner": "human"}


@router.post("/ops/conversations/{conversation_id}/handback")
def human_handback(conversation_id: str, db: Session = Depends(get_db)) -> dict[str, str]:
    """Return conversation ownership back to the AI agent."""
    conv = db.scalar(select(Conversation).where(Conversation.id == conversation_id))
    if conv is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")
    conv.owner = "agent"
    conv.updated_at = datetime.now(UTC)
    db.add(
        TimelineEvent(
            awb=conv.awb,
            conversation_id=conv.id,
            event_type="human_handback",
            actor="human",
            summary="Human ops agent handed conversation back to AI agent",
        )
    )
    db.commit()
    return {"owner": "agent"}


@router.post("/ops/conversations/{conversation_id}/human-message")
def post_human_message(
    conversation_id: str,
    payload: ChatMessageIn,
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Send a manual message from an ops agent (auto-sets owner=human)."""
    conv = db.scalar(select(Conversation).where(Conversation.id == conversation_id))
    if conv is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")
    if conv.owner != "human":
        conv.owner = "human"
        db.add(
            TimelineEvent(
                awb=conv.awb,
                conversation_id=conv.id,
                event_type="human_takeover",
                actor="human",
                summary="Human ops agent took over via manual reply",
            )
        )
    db.add(
        Message(
            conversation_id=conv.id,
            direction="outbound",
            sender="human",
            content=payload.text,
            redacted_content=redact_for_logs(payload.text),
        )
    )
    db.commit()
    return {"status": "sent"}


@router.post("/ops/poll-ndr")
def trigger_ndr_poll(
    db: Session = Depends(get_db),
    tms_client: TMSClient = Depends(get_tms_client),
) -> dict[str, int]:
    """Poll paginated NDR events from TMS and ingest new records."""
    settings = get_settings()
    if not settings.tms_api_key:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="TMS_API_KEY is not configured",
        )
    try:
        return poll_and_ingest_ndrs(db, tms_client, settings.tms_api_key)
    except TMSError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc


@router.post("/webhooks/tms")
def tms_webhook(event: dict[str, Any], db: Session = Depends(get_db)) -> dict[str, Any]:
    """Optional webhook receiver for ndr.created events."""
    payload = event.get("data") if isinstance(event.get("data"), dict) else event
    if "ndr_id" not in payload or "awb" not in payload:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing ndr_id or awb",
        )
    inserted = ingest_ndr_event(db, payload)
    return {"accepted": True, "inserted": inserted}


@router.get("/ops/brands")
def list_brand_configs(db: Session = Depends(get_db)) -> dict[str, Any]:
    """List per-brand configurations (auto-seeding the 10 pilot brands if empty)."""
    seed_brand_configs(db)
    rows = db.scalars(select(BrandConfig).order_by(BrandConfig.brand_name)).all()
    return {
        "items": [
            {
                "brand_name": b.brand_name,
                "tone": b.tone,
                "allowed_actions": b.allowed_actions,
                "enabled_languages": b.enabled_languages,
            }
            for b in rows
        ]
    }


@router.patch("/ops/brands/{brand_name}")
def update_brand_config(
    brand_name: str,
    patch: BrandConfigPatch,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Update tone, allowed actions, or enabled languages for a brand."""
    brand = db.scalar(select(BrandConfig).where(BrandConfig.brand_name == brand_name))
    if brand is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Brand not found")
    if patch.tone is not None:
        brand.tone = patch.tone
    if patch.allowed_actions is not None:
        brand.allowed_actions = patch.allowed_actions
    if patch.enabled_languages is not None:
        brand.enabled_languages = patch.enabled_languages
    db.commit()
    return {
        "brand_name": brand.brand_name,
        "tone": brand.tone,
        "allowed_actions": brand.allowed_actions,
        "enabled_languages": brand.enabled_languages,
    }
