"""Idempotent TMS write-back service with lost-response reconciliation."""

import hashlib
import json
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import ActionOperation, Shipment, TimelineEvent
from app.tms.client import TMSClient
from app.tms.exceptions import TMSAmbiguousWriteError, TMSError


def compute_payload_fingerprint(payload: dict[str, Any]) -> str:
    """Return a stable SHA-256 hex digest for a write payload."""
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def build_idempotency_key(conversation_id: str, action_type: str, fingerprint: str) -> str:
    """Build deterministic idempotency key for a conversation action."""
    raw = f"{conversation_id}:{action_type}:{fingerprint}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:40]


def _is_action_reflected_in_shipment(
    action_type: str,
    payload: dict[str, Any],
    shipment: dict[str, Any],
) -> bool:
    """Check whether GET /v1/shipments/{awb} already reflects the intended write."""
    status = str(shipment.get("status") or "").upper()
    if action_type == "reattempt":
        next_attempt = shipment.get("next_attempt") or {}
        return (
            status == "REATTEMPT_SCHEDULED"
            and next_attempt.get("date") == payload.get("date")
            and next_attempt.get("slot") == payload.get("slot")
        )
    if action_type == "address_update":
        addr = shipment.get("address") or {}
        return (
            addr.get("pincode") == payload.get("pincode")
            and addr.get("line1") == payload.get("line1")
        )
    if action_type == "prepaid":
        return str(shipment.get("payment_mode") or "").lower() == "prepaid"
    if action_type == "rto":
        return "RTO" in status
    if action_type == "opt_out":
        return shipment.get("opted_out") is True
    return False


def _dispatch_write(
    tms_client: TMSClient,
    api_key: str,
    awb: str,
    action_type: str,
    payload: dict[str, Any],
    idempotency_key: str,
) -> dict[str, Any]:
    """Dispatch the concrete TMSClient write method."""
    if action_type == "reattempt":
        return tms_client.schedule_reattempt(
            api_key,
            awb,
            date=payload["date"],
            slot=payload["slot"],
            note=payload.get("note", ""),
            idempotency_key=idempotency_key,
        )
    if action_type == "address_update":
        return tms_client.update_address(
            api_key,
            awb,
            line1=payload["line1"],
            landmark=payload.get("landmark", ""),
            city=payload.get("city", ""),
            pincode=payload["pincode"],
            idempotency_key=idempotency_key,
        )
    if action_type == "prepaid":
        return tms_client.switch_to_prepaid(api_key, awb, idempotency_key=idempotency_key)
    if action_type == "rto":
        return tms_client.confirm_rto(
            api_key,
            awb,
            reason=payload.get("reason", "Customer confirmed RTO"),
            idempotency_key=idempotency_key,
        )
    if action_type == "opt_out":
        return tms_client.opt_out(api_key, awb, idempotency_key=idempotency_key)
    raise ValueError(f"Unsupported TMS action_type: {action_type}")


def _update_local_shipment_status(db: Session, awb: str, tms_resp: dict[str, Any]) -> None:
    shipment = db.scalar(select(Shipment).where(Shipment.awb == awb))
    if shipment is None:
        return
    if tms_resp.get("status"):
        shipment.tms_status = str(tms_resp["status"])
    if tms_resp.get("payment_mode"):
        shipment.payment_mode = str(tms_resp["payment_mode"])
    addr = tms_resp.get("address")
    if isinstance(addr, dict) and addr.get("pincode"):
        shipment.pincode = str(addr["pincode"])
    shipment.updated_at = datetime.now(UTC)


def execute_tms_write(
    db: Session,
    tms_client: TMSClient,
    api_key: str,
    *,
    conversation_id: str,
    awb: str,
    action_type: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Execute an idempotent TMS write with lost-response reconciliation."""
    fingerprint = compute_payload_fingerprint(payload)
    idem_key = build_idempotency_key(conversation_id, action_type, fingerprint)

    op = db.scalar(
        select(ActionOperation).where(ActionOperation.idempotency_key == idem_key)
    )
    if op is not None and op.status == "verified":
        return {"status": "verified", "reconciled": False, "idempotency_key": idem_key}

    if op is None:
        op = ActionOperation(
            idempotency_key=idem_key,
            conversation_id=conversation_id,
            awb=awb,
            action_type=action_type,
            payload_fingerprint=fingerprint,
            payload=payload,
            status="pending",
            attempt_count=0,
        )
        db.add(op)
        db.commit()
    elif op.status == "ambiguous":
        shipment_state = tms_client.get_shipment(api_key, awb)
        if _is_action_reflected_in_shipment(action_type, payload, shipment_state):
            op.status = "verified"
            _update_local_shipment_status(db, awb, shipment_state)
            db.add(
                TimelineEvent(
                    awb=awb,
                    conversation_id=conversation_id,
                    event_type="action_reconciled_verified",
                    actor="system",
                    summary=f"Reconciled {action_type} as already applied in TMS",
                )
            )
            db.commit()
            return {
                "status": "verified",
                "reconciled": True,
                "idempotency_key": idem_key,
                "tms_response": shipment_state,
            }

    op.attempt_count += 1
    db.commit()

    try:
        resp = _dispatch_write(tms_client, api_key, awb, action_type, payload, idem_key)
        op.status = "verified"
        op.tms_reference = str(resp.get("status") or "ok")
        _update_local_shipment_status(db, awb, resp)
        db.add(
            TimelineEvent(
                awb=awb,
                conversation_id=conversation_id,
                event_type="action_verified",
                actor="system",
                summary=f"TMS {action_type} verified",
                details={"action_type": action_type, "tms_status": resp.get("status")},
            )
        )
        db.commit()
        return {
            "status": "verified",
            "reconciled": False,
            "idempotency_key": idem_key,
            "tms_response": resp,
        }
    except TMSAmbiguousWriteError as exc:
        op.status = "ambiguous"
        op.last_error = str(exc)
        db.add(
            TimelineEvent(
                awb=awb,
                conversation_id=conversation_id,
                event_type="action_ambiguous",
                actor="system",
                summary=f"Write response lost/timed out for {action_type}; reconciling",
            )
        )
        db.commit()

        shipment_state = tms_client.get_shipment(api_key, awb)
        if _is_action_reflected_in_shipment(action_type, payload, shipment_state):
            op.status = "verified"
            op.tms_reference = str(shipment_state.get("status") or "reconciled")
            _update_local_shipment_status(db, awb, shipment_state)
            db.add(
                TimelineEvent(
                    awb=awb,
                    conversation_id=conversation_id,
                    event_type="action_reconciled_verified",
                    actor="system",
                    summary=f"Reconciled {action_type} as succeeded in TMS without duplicate write",
                )
            )
            db.commit()
            return {
                "status": "verified",
                "reconciled": True,
                "idempotency_key": idem_key,
                "tms_response": shipment_state,
            }

        # Not reflected yet: safe bounded retry with exact same Idempotency-Key
        op.attempt_count += 1
        resp = _dispatch_write(tms_client, api_key, awb, action_type, payload, idem_key)
        op.status = "verified"
        op.tms_reference = str(resp.get("status") or "ok")
        _update_local_shipment_status(db, awb, resp)
        db.add(
            TimelineEvent(
                awb=awb,
                conversation_id=conversation_id,
                event_type="action_verified",
                actor="system",
                summary=f"TMS {action_type} verified on idempotent retry",
            )
        )
        db.commit()
        return {
            "status": "verified",
            "reconciled": True,
            "idempotency_key": idem_key,
            "tms_response": resp,
        }
    except TMSError as exc:
        op.status = "failed"
        op.last_error = str(exc)
        db.add(
            TimelineEvent(
                awb=awb,
                conversation_id=conversation_id,
                event_type="action_failed",
                actor="system",
                summary=f"TMS {action_type} failed: {type(exc).__name__}",
            )
        )
        db.commit()
        raise
