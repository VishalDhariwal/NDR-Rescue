"""Idempotent NDR event ingestion from TMS polling or webhooks."""

import hashlib
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import NDREvent, Shipment, TimelineEvent
from app.tms.client import TMSClient


def _hash_customer(phone: str | None) -> str | None:
    if not phone:
        return None
    return hashlib.sha256(phone.strip().encode("utf-8")).hexdigest()


def _parse_iso_dt(value: str | None) -> datetime | None:
    if not value:
        return None
    return datetime.fromisoformat(value)


def ingest_ndr_event(db: Session, event: dict[str, Any]) -> bool:
    """Persist an NDR event idempotently. Returns True if newly inserted, False if duplicate."""
    ndr_id = str(event["ndr_id"])
    existing = db.scalar(select(NDREvent).where(NDREvent.ndr_id == ndr_id))
    if existing is not None:
        return False

    awb = str(event["awb"])
    customer = event.get("customer") or {}
    address = event.get("address") or {}
    customer_hash = _hash_customer(customer.get("phone"))

    shipment = db.scalar(select(Shipment).where(Shipment.awb == awb))
    if shipment is None:
        shipment = Shipment(
            awb=awb,
            brand=str(event.get("brand") or "Unknown"),
            payment_mode=str(event.get("payment_mode") or "COD"),
            cod_amount=int(event.get("cod_amount") or 0),
            tms_status="NDR",
            city=address.get("city"),
            pincode=address.get("pincode"),
            customer_hash=customer_hash,
            items_summary=event.get("items"),
        )
        db.add(shipment)
        db.flush()

    safe_metadata = {
        "brand": event.get("brand"),
        "preferred_language": customer.get("preferred_language"),
        "city": address.get("city"),
        "pincode": address.get("pincode"),
    }

    ndr_row = NDREvent(
        ndr_id=ndr_id,
        awb=awb,
        reason_code=str(event["reason_code"]),
        courier_remark=event.get("courier_remark"),
        attempt_no=int(event.get("attempt_no") or 1),
        attempted_at=_parse_iso_dt(event.get("attempted_at")),
        status="open",
        raw_metadata=safe_metadata,
    )
    db.add(ndr_row)
    db.add(
        TimelineEvent(
            awb=awb,
            event_type="ndr_received",
            actor="system",
            summary=f"NDR {ndr_id} received ({event['reason_code']})",
            details={
                "ndr_id": ndr_id,
                "reason_code": event["reason_code"],
                "attempt_no": event.get("attempt_no"),
            },
        )
    )
    db.commit()
    return True


def poll_and_ingest_ndrs(
    db: Session,
    tms_client: TMSClient,
    api_key: str,
    *,
    status: str = "open",
) -> dict[str, int]:
    """Poll all paginated NDR events from TMS and ingest new ones."""
    events = tms_client.list_all_ndr_events(api_key, status=status)
    inserted = 0
    skipped = 0
    for ev in events:
        if ingest_ndr_event(db, ev):
            inserted += 1
        else:
            skipped += 1
    return {"fetched": len(events), "inserted": inserted, "skipped": skipped}
