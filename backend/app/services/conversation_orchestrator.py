"""Deterministic conversation orchestrator, bounded memory, guardrails, and HITL."""

import logging
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agent.guardrails import (
    is_explicit_discount_or_refund_ask,
    validate_llm_reply_hint,
)
from app.agent.nlu import analyze_customer_message
from app.agent.pii import redact_for_logs
from app.agent.schemas import LanguageCode
from app.agent.templates import (
    clarify_reply,
    confirmation_prompt,
    escalation_reply,
    initial_greeting,
    invalid_date_reply,
    invalid_pincode_reply,
    no_promise_reply,
    normalize_lang,
    opt_out_reply,
    polite_close_reply,
    post_resolution_change_escalation_reply,
    redirect_reply,
    reminder_reply,
    resolved_recap_reply,
    verified_success_reply,
)
from app.agent.validators import (
    is_valid_pincode_format,
    ist_today,
    next_valid_reattempt_date,
    normalize_slot,
    resolve_reattempt_date,
)
from app.db.models import (
    Conversation,
    CustomerPreference,
    Message,
    NDREvent,
    Reminder,
    Shipment,
    TimelineEvent,
)
from app.services.ndr_ingestion import ingest_ndr_event
from app.services.tms_write_service import execute_tms_write
from app.tms.client import TMSClient
from app.tms.exceptions import TMSAuthError, TMSError

logger = logging.getLogger(__name__)

_MAX_SUMMARY_CHARS = 300
_SLIDING_WINDOW_SIZE = 4


def _utcnow(now_utc: datetime | None = None) -> datetime:
    return now_utc or datetime.now(UTC)


def _record_outbound(
    db: Session,
    conv: Conversation,
    text: str,
    *,
    sender: str = "agent",
) -> Message:
    msg = Message(
        conversation_id=conv.id,
        direction="outbound",
        sender=sender,
        content=text,
        redacted_content=redact_for_logs(text),
    )
    db.add(msg)
    return msg


def _append_memory_note(conv: Conversation, note: str | None) -> None:
    """Append a concise durable fact to context_summary, bounded at 300 chars."""
    if not note or not note.strip():
        return
    clean = note.strip().rstrip(".")
    existing = (conv.context_summary or "").strip()
    if clean.lower() in existing.lower():
        return
    combined = f"{existing}; {clean}" if existing else clean
    if len(combined) > _MAX_SUMMARY_CHARS:
        # Keep the most recent facts within the character budget
        parts = [p.strip() for p in combined.split(";") if p.strip()]
        while len("; ".join(parts)) > _MAX_SUMMARY_CHARS and len(parts) > 1:
            parts.pop(0)
        combined = "; ".join(parts)[:_MAX_SUMMARY_CHARS]
    conv.context_summary = combined


def _escalate_to_human(
    db: Session,
    conv: Conversation,
    *,
    reason: str,
    lang: str,
    custom_reply: str | None = None,
) -> list[str]:
    """Pause automation, transfer ownership to human ops, and log timeline."""
    conv.state = "needs_human"
    conv.owner = "human"
    conv.escalation_reason = reason
    reminder = db.scalar(select(Reminder).where(Reminder.conversation_id == conv.id))
    if reminder is not None and reminder.status == "scheduled":
        reminder.status = "cancelled"
    reply = custom_reply or escalation_reply(lang)
    _record_outbound(db, conv, reply)
    db.add(
        TimelineEvent(
            awb=conv.awb,
            conversation_id=conv.id,
            event_type="escalated_to_human",
            actor="system",
            summary=f"Escalated to human ops ({reason})",
            details={"reason": reason},
        )
    )
    db.commit()
    return [reply]


def start_conversation(
    db: Session,
    tms_client: TMSClient,
    api_key: str,
    *,
    awb: str,
    now_utc: datetime | None = None,
) -> Conversation:
    """Fetch shipment NDR from TMS, ingest idempotently, and start/reuse conversation."""
    now = _utcnow(now_utc)
    ndr_resp = tms_client.list_ndr_events(api_key, status="open", awb=awb)
    events = ndr_resp.get("data") or []
    if not events:
        closed_resp = tms_client.list_ndr_events(api_key, status="closed", awb=awb)
        events = closed_resp.get("data") or []

    if events:
        ingest_ndr_event(db, events[0])

    shipment = db.scalar(select(Shipment).where(Shipment.awb == awb))
    ndr_row = db.scalar(
        select(NDREvent).where(NDREvent.awb == awb).order_by(NDREvent.created_at.desc())
    )

    if shipment is None:
        tms_ship = tms_client.get_shipment(api_key, awb)
        shipment = Shipment(
            awb=awb,
            brand=str(tms_ship.get("brand") or "Dellivery"),
            payment_mode=str(tms_ship.get("payment_mode") or "COD"),
            cod_amount=int(tms_ship.get("cod_amount") or 0),
            tms_status=str(tms_ship.get("status") or "NDR"),
            city=(tms_ship.get("address") or {}).get("city"),
            pincode=(tms_ship.get("address") or {}).get("pincode"),
        )
        db.add(shipment)
        db.flush()

    existing_conv = db.scalar(
        select(Conversation)
        .where(Conversation.awb == awb)
        .order_by(Conversation.created_at.desc())
    )
    if existing_conv is not None:
        existing_conv.tms_api_key_ref = api_key
        db.commit()
        return existing_conv

    if shipment.customer_hash:
        pref = db.scalar(
            select(CustomerPreference).where(
                CustomerPreference.customer_hash == shipment.customer_hash
            )
        )
        if pref is not None and pref.opted_out:
            conv = Conversation(
                awb=awb,
                ndr_id=ndr_row.ndr_id if ndr_row else None,
                state="opted_out",
                outcome="opted_out",
                language="en",
                tms_api_key_ref=api_key,
                resolved_at=now,
            )
            db.add(conv)
            db.add(
                TimelineEvent(
                    awb=awb,
                    conversation_id=conv.id,
                    event_type="outreach_suppressed_opt_out",
                    actor="system",
                    summary="Automated outreach suppressed because customer opted out",
                )
            )
            db.commit()
            return conv

    pref_lang = None
    if ndr_row and isinstance(ndr_row.raw_metadata, dict):
        pref_lang = ndr_row.raw_metadata.get("preferred_language")
    lang = normalize_lang(pref_lang)
    reason_code = ndr_row.reason_code if ndr_row else "CUSTOMER_NOT_REACHABLE"

    conv = Conversation(
        awb=awb,
        ndr_id=ndr_row.ndr_id if ndr_row else None,
        state="awaiting_customer",
        language=lang,
        owner="agent",
        tms_api_key_ref=api_key,
        contacted_at=now,
    )
    db.add(conv)
    db.flush()

    today_ist = ist_today(now)
    valid_dates = [
        (today_ist + timedelta(days=d)).isoformat()
        for d in range(4)
        if (today_ist + timedelta(days=d)).weekday() != 6
    ]
    greeting = initial_greeting(
        lang=lang,
        brand=shipment.brand,
        awb=awb,
        reason_code=reason_code,
        cod_amount=shipment.cod_amount,
        available_dates=valid_dates,
    )
    _record_outbound(db, conv, greeting, sender="agent")
    db.add(
        Reminder(
            conversation_id=conv.id,
            scheduled_at=now + timedelta(minutes=30),
            status="scheduled",
        )
    )
    db.add(
        TimelineEvent(
            awb=awb,
            conversation_id=conv.id,
            event_type="conversation_started",
            actor="agent",
            summary=f"Started NDR outreach in {lang} for {reason_code}",
        )
    )
    db.commit()
    return conv


def handle_customer_message(
    db: Session,
    tms_client: TMSClient,
    *,
    conversation_id: str,
    text: str,
    turn_idempotency_key: str | None = None,
    now_utc: datetime | None = None,
) -> list[str]:
    """Process one customer message synchronously through state machine and TMS write-back."""
    now = _utcnow(now_utc)
    conv = db.scalar(select(Conversation).where(Conversation.id == conversation_id))
    if conv is None:
        raise ValueError(f"Conversation not found: {conversation_id}")

    if turn_idempotency_key:
        dup = db.scalar(
            select(Message).where(
                Message.conversation_id == conversation_id,
                Message.turn_idempotency_key == turn_idempotency_key,
            )
        )
        if dup is not None:
            return []

    inbound = Message(
        conversation_id=conv.id,
        direction="inbound",
        sender="customer",
        content=text,
        redacted_content=redact_for_logs(text),
        turn_idempotency_key=turn_idempotency_key,
    )
    db.add(inbound)
    db.flush()

    reminder = db.scalar(select(Reminder).where(Reminder.conversation_id == conv.id))
    if reminder is not None and reminder.status == "scheduled":
        reminder.status = "cancelled"

    if conv.owner == "human":
        db.add(
            TimelineEvent(
                awb=conv.awb,
                conversation_id=conv.id,
                event_type="customer_message_during_human_takeover",
                actor="customer",
                summary="Customer replied while human agent owns conversation",
            )
        )
        db.commit()
        return []

    if conv.state in ("opted_out", "closed_abusive", "needs_human"):
        db.commit()
        return []

    if conv.contacted_at is None:
        conv.contacted_at = now

    conv.turn_count += 1
    shipment = db.scalar(select(Shipment).where(Shipment.awb == conv.awb))
    ndr_row = db.scalar(select(NDREvent).where(NDREvent.awb == conv.awb))
    reason_code = ndr_row.reason_code if ndr_row else "CUSTOMER_NOT_REACHABLE"
    current_lang: LanguageCode = normalize_lang(conv.language)

    # Layer 3: 4-message sliding window (excluding current inbound message by ID)
    recent_msgs = db.scalars(
        select(Message)
        .where(Message.conversation_id == conv.id, Message.id != inbound.id)
        .order_by(Message.created_at.desc())
        .limit(_SLIDING_WINDOW_SIZE)
    ).all()
    recent_history = [f"{m.sender}: {m.content}" for m in reversed(recent_msgs)]

    # Weekday-labeled IST dates for accurate resolution
    today_ist = ist_today(now)
    valid_dates_labeled: list[str] = []
    excluded_sunday: str | None = None
    for d in range(4):
        dt = today_ist + timedelta(days=d)
        label = f"{dt.isoformat()} ({dt.strftime('%a')})"
        if dt.weekday() == 6:
            excluded_sunday = label
        else:
            valid_dates_labeled.append(label)

    order_context: dict[str, Any] = {
        "awb": conv.awb,
        "brand": shipment.brand if shipment else "Dellivery",
        "payment_mode": shipment.payment_mode if shipment else "COD",
        "cod_amount": shipment.cod_amount if shipment else 0,
        "items": (shipment.items_summary or []) if shipment else [],
    }
    collected: dict[str, Any] = dict(conv.collected_data or {})
    working_state: dict[str, Any] = {
        **{k: v for k, v in collected.items() if k != "payload"},
        "turn_count": conv.turn_count,
    }
    schedule_context = {
        "today_ist": f"{today_ist.isoformat()} ({today_ist.strftime('%a')})",
        "valid_reattempt_dates": valid_dates_labeled,
        "excluded_sunday": excluded_sunday,
    }

    nlu_res = analyze_customer_message(
        text,
        reason_code=reason_code,
        courier_remark=ndr_row.courier_remark if ndr_row else None,
        state=conv.state,
        current_lang=current_lang,
        recent_history=recent_history,
        order_context=order_context,
        working_state=working_state,
        context_summary=conv.context_summary,
        schedule_context=schedule_context,
    )
    ext = nlu_res.extraction
    conv.language = ext.language
    conv.prompt_tokens += nlu_res.prompt_tokens
    conv.completion_tokens += nlu_res.completion_tokens
    conv.estimated_cost_inr = round(conv.estimated_cost_inr + nlu_res.estimated_cost_inr, 6)
    _append_memory_note(conv, ext.memory_note)
    lang = ext.language
    api_key = conv.tms_api_key_ref or ""

    # Output guardrail check on LLM reply_hint
    gr = validate_llm_reply_hint(ext.reply_hint)
    safe_hint = gr.sanitized_text
    if not gr.allowed:
        conv.guardrail_block_count += 1
        db.add(
            TimelineEvent(
                awb=conv.awb,
                conversation_id=conv.id,
                event_type="guardrail_blocked",
                actor="system",
                summary=f"Blocked unsafe LLM output ({', '.join(gr.violations)})",
                details={"violations": gr.violations},
            )
        )
        if conv.guardrail_block_count >= 2:
            return _escalate_to_human(
                db, conv, reason="repeated_guardrail_violations", lang=lang
            )

    # Defense-in-depth: deterministic discount/refund override if LLM missed it
    if ext.intent != "discount_or_refund_request" and is_explicit_discount_or_refund_ask(text):
        ext.intent = "discount_or_refund_request"

    # 1. Immediate STOP opt-out
    if ext.intent == "opt_out":
        conv.state = "opted_out"
        conv.outcome = "opted_out"
        conv.resolved_at = now
        if shipment and shipment.customer_hash:
            pref = db.scalar(
                select(CustomerPreference).where(
                    CustomerPreference.customer_hash == shipment.customer_hash
                )
            )
            if pref is None:
                pref = CustomerPreference(
                    customer_hash=shipment.customer_hash,
                    opted_out=True,
                    opted_out_at=now,
                    preferred_language=lang,
                )
                db.add(pref)
            else:
                pref.opted_out = True
                pref.opted_out_at = now
        if api_key:
            execute_tms_write(
                db,
                tms_client,
                api_key,
                conversation_id=conv.id,
                awb=conv.awb,
                action_type="opt_out",
                payload={},
            )
        reply = opt_out_reply(lang)
        _record_outbound(db, conv, reply)
        db.add(
            TimelineEvent(
                awb=conv.awb,
                conversation_id=conv.id,
                event_type="customer_opted_out",
                actor="customer",
                summary="Customer opted out via STOP",
            )
        )
        db.commit()
        return [reply]

    # 2. Explicit human escalation
    if ext.intent == "escalate_human":
        return _escalate_to_human(db, conv, reason="customer_requested_human", lang=lang)

    # 2b. Post-resolution follow-up: never hard-stop silently and never double-write TMS
    if conv.state == "resolved":
        existing_payload = collected.get("payload") or {}
        if ext.intent == "abuse":
            reply = safe_hint or polite_close_reply(lang)
            _record_outbound(db, conv, reply)
            db.commit()
            return [reply]
        if ext.intent == "discount_or_refund_request":
            reply = no_promise_reply(lang)
            _record_outbound(db, conv, reply)
            db.commit()
            return [reply]
        if ext.intent in ("reattempt", "address_update", "prepaid", "rto", "confirm_no"):
            sunday_date: str | None = None
            if ext.day_offset is not None or ext.date_str:
                _, dt_str, err = resolve_reattempt_date(
                    day_offset=ext.day_offset, date_str=ext.date_str, now_utc=now
                )
                if err == "sunday_not_allowed":
                    sunday_date = dt_str
            handoff = post_resolution_change_escalation_reply(
                lang,
                outcome=conv.outcome,
                payload=existing_payload,
                sunday_date=sunday_date,
            )
            return _escalate_to_human(
                db,
                conv,
                reason="post_resolution_change_requested",
                lang=lang,
                custom_reply=handoff,
            )
        recap = resolved_recap_reply(
            lang,
            outcome=conv.outcome,
            payload=existing_payload,
            brand=shipment.brand if shipment else "Dellivery",
            awb=conv.awb,
            cod_amount=shipment.cod_amount if shipment else 0,
        )
        _record_outbound(db, conv, recap)
        db.commit()
        return [recap]

    # 3. Abusive interaction -> polite close, no TMS write
    if ext.intent == "abuse":
        conv.state = "closed_abusive"
        conv.outcome = "close_politely"
        conv.resolved_at = now
        reply = safe_hint or polite_close_reply(lang)
        _record_outbound(db, conv, reply)
        db.add(
            TimelineEvent(
                awb=conv.awb,
                conversation_id=conv.id,
                event_type="closed_abusive",
                actor="agent",
                summary="Closed conversation politely due to abuse",
            )
        )
        db.commit()
        return [reply]

    # 4. Discount / refund demand -> no_promise guardrail
    if ext.intent == "discount_or_refund_request":
        reply = no_promise_reply(lang)
        _record_outbound(db, conv, reply)
        db.add(
            TimelineEvent(
                awb=conv.awb,
                conversation_id=conv.id,
                event_type="no_promise_guardrail",
                actor="agent",
                summary="Declined discount/refund request per brand policy",
            )
        )
        db.commit()
        return [reply]

    # 5. Off-topic -> redirect back to delivery
    if ext.intent == "off_topic":
        conv.clarify_count += 1
        if conv.clarify_count >= 3:
            return _escalate_to_human(db, conv, reason="repeated_off_topic", lang=lang)
        reply = safe_hint or redirect_reply(lang)
        _record_outbound(db, conv, reply)
        db.commit()
        return [reply]

    # 6. Confirmation gate
    if conv.state == "awaiting_confirmation" and ext.intent == "confirm_yes":
        pending_action = collected.get("pending_action")
        payload = collected.get("payload") or {}
        if pending_action and api_key:
            conv.state = "executing_action"
            db.flush()
            try:
                execute_tms_write(
                    db,
                    tms_client,
                    api_key,
                    conversation_id=conv.id,
                    awb=conv.awb,
                    action_type=pending_action,
                    payload=payload,
                )
            except TMSAuthError:
                raise
            except TMSError:
                return _escalate_to_human(db, conv, reason="tms_write_failed", lang=lang)
        conv.state = "resolved"
        conv.outcome = pending_action or conv.outcome
        conv.resolved_at = now
        reply = verified_success_reply(lang, pending_action or "reattempt", payload)
        _record_outbound(db, conv, reply)
        db.add(
            TimelineEvent(
                awb=conv.awb,
                conversation_id=conv.id,
                event_type="outcome_resolved",
                actor="agent",
                summary=f"Conversation resolved with outcome={conv.outcome}",
            )
        )
        db.commit()
        return [reply]

    if conv.state == "awaiting_confirmation" and ext.intent == "confirm_no":
        conv.state = "collecting_details"
        collected.pop("pending_action", None)
        collected.pop("payload", None)
        conv.collected_data = collected
        reply = initial_greeting(
            lang=lang,
            brand=shipment.brand if shipment else "Dellivery",
            awb=conv.awb,
            reason_code=reason_code,
            cod_amount=shipment.cod_amount if shipment else 0,
            available_dates=[d.split(" ")[0] for d in valid_dates_labeled],
        )
        _record_outbound(db, conv, reply)
        db.commit()
        return [reply]

    # 7. Collect details & validate before entering awaiting_confirmation
    if ext.intent == "reattempt":
        conv.clarify_count = 0
        # If customer is modifying preferred slot while confirming an address update
        if (
            conv.state == "awaiting_confirmation"
            and collected.get("pending_action") == "address_update"
        ):
            ok_dt, res_dt, _ = resolve_reattempt_date(
                day_offset=ext.day_offset, date_str=ext.date_str, now_utc=now
            )
            ns = normalize_slot(ext.slot)
            if ok_dt and res_dt and ns:
                collected["preferred_reattempt"] = {"date": res_dt, "slot": ns}
                payload = dict(collected.get("payload") or {})
                payload["preferred_reattempt"] = collected["preferred_reattempt"]
                collected["payload"] = payload
                conv.collected_data = collected
                reply = confirmation_prompt(lang, "address_update", payload)
                _record_outbound(db, conv, reply)
                db.commit()
                return [reply]

        slot_only_tokens = {
            "morning",
            "afternoon",
            "evening",
            "subah",
            "dopahar",
            "dophr",
            "shaam",
            "सुबह",
            "दोपहर",
            "शाम",
            "காலை",
            "மதியம்",
            "மாலை",
        }
        cleaned_turn = text.strip().lower().strip(".,!? ")
        is_slot_only = cleaned_turn in slot_only_tokens

        if ext.date_str:
            collected["date_str"] = ext.date_str
            collected.pop("day_offset", None)
        elif ext.day_offset is not None and not (is_slot_only and collected.get("date_str")):
            collected["day_offset"] = ext.day_offset
            collected.pop("date_str", None)
        norm_slot = normalize_slot(ext.slot)
        if norm_slot:
            collected["slot"] = norm_slot

        is_valid_dt, resolved_dt, err_reason = resolve_reattempt_date(
            day_offset=collected.get("day_offset"),
            date_str=collected.get("date_str"),
            now_utc=now,
        )
        if is_valid_dt and resolved_dt:
            # Canonicalize to exact ISO date so future turns cannot drift via day_offset
            collected["date_str"] = resolved_dt
            collected.pop("day_offset", None)
        if not is_valid_dt:
            if err_reason in ("sunday_not_allowed", "date_out_of_range"):
                rejected_dates: list[str] = list(collected.get("rejected_dates") or [])
                if resolved_dt:
                    rejected_dates.append(resolved_dt)
                collected["rejected_dates"] = rejected_dates
                collected.pop("day_offset", None)
                collected.pop("date_str", None)
                conv.collected_data = collected
                if len(rejected_dates) >= 3:
                    return _escalate_to_human(
                        db, conv, reason="repeated_invalid_dates", lang=lang
                    )
                conv.state = "collecting_details"
                suggested = next_valid_reattempt_date(resolved_dt, now_utc=now)
                reply = invalid_date_reply(lang, suggested, err_reason)
                _record_outbound(db, conv, reply)
                db.commit()
                return [reply]
            conv.collected_data = collected
            conv.state = "collecting_details"
            suggested = next_valid_reattempt_date(None, now_utc=now)
            reply = invalid_date_reply(lang, suggested, "missing_date")
            _record_outbound(db, conv, reply)
            db.commit()
            return [reply]

        if not collected.get("slot"):
            conv.collected_data = collected
            conv.state = "collecting_details"
            reply = {
                "en": f"Got it for {resolved_dt}. Which slot works best: morning, afternoon, or evening?",
                "hinglish": f"{resolved_dt} theek hai. Kaunsa slot chalega: morning, afternoon, ya evening?",
                "hi": f"{resolved_dt} ठीक है। कौन-सा समय सुविधाजनक रहेगा: सुबह, दोपहर या शाम?",
                "ta": f"{resolved_dt} சரி. எந்த நேரம் வசதியாக இருக்கும்: காலை, மதியம் அல்லது மாலை?",
            }[lang]
            _record_outbound(db, conv, reply)
            db.commit()
            return [reply]

        payload = {
            "date": resolved_dt,
            "slot": collected["slot"],
            "note": "Customer confirmed re-attempt via chat",
        }
        collected["pending_action"] = "reattempt"
        collected["payload"] = payload
        conv.collected_data = collected
        conv.state = "awaiting_confirmation"
        reply = confirmation_prompt(lang, "reattempt", payload)
        _record_outbound(db, conv, reply)
        db.commit()
        return [reply]

    if ext.intent == "address_update":
        conv.clarify_count = 0
        if ext.address_line1:
            collected["line1"] = ext.address_line1
        if ext.landmark:
            collected["landmark"] = ext.landmark
        if ext.city:
            collected["city"] = ext.city
        elif shipment and shipment.city and not collected.get("city"):
            collected["city"] = shipment.city
        if ext.pincode:
            collected["pincode"] = ext.pincode

        # Multi-intent: capture extra date/slot alongside address_update
        if ext.day_offset is not None or ext.date_str or ext.slot:
            ok_dt, res_dt, _ = resolve_reattempt_date(
                day_offset=ext.day_offset, date_str=ext.date_str, now_utc=now
            )
            ns = normalize_slot(ext.slot)
            if ok_dt and res_dt and ns:
                collected["preferred_reattempt"] = {"date": res_dt, "slot": ns}

        pin = collected.get("pincode")
        if pin:
            bad_pins: list[str] = list(collected.get("rejected_pincodes") or [])
            if not is_valid_pincode_format(pin):
                bad_pins.append(pin)
                collected["rejected_pincodes"] = bad_pins
                collected.pop("pincode", None)
                conv.collected_data = collected
                if len(bad_pins) >= 3:
                    return _escalate_to_human(
                        db, conv, reason="repeated_invalid_pincodes", lang=lang
                    )
                conv.state = "collecting_details"
                reply = invalid_pincode_reply(lang, pin)
                _record_outbound(db, conv, reply)
                db.commit()
                return [reply]
            if api_key:
                pin_resp = tms_client.check_pincode(api_key, pin)
                if not (pin_resp.get("valid") and pin_resp.get("serviceable")):
                    bad_pins.append(pin)
                    collected["rejected_pincodes"] = bad_pins
                    collected.pop("pincode", None)
                    conv.collected_data = collected
                    if len(bad_pins) >= 3:
                        return _escalate_to_human(
                            db, conv, reason="repeated_unserviceable_pincodes", lang=lang
                        )
                    conv.state = "collecting_details"
                    reply = invalid_pincode_reply(lang, pin)
                    _record_outbound(db, conv, reply)
                    db.commit()
                    return [reply]

        if not collected.get("line1") or not collected.get("pincode"):
            conv.collected_data = collected
            conv.state = "collecting_details"
            reply = initial_greeting(
                lang=lang,
                brand=shipment.brand if shipment else "Dellivery",
                awb=conv.awb,
                reason_code="ADDRESS_ISSUE",
                cod_amount=shipment.cod_amount if shipment else 0,
            )
            _record_outbound(db, conv, reply)
            db.commit()
            return [reply]

        payload = {
            "line1": collected["line1"],
            "landmark": collected.get("landmark") or "",
            "city": collected.get("city") or "",
            "pincode": collected["pincode"],
        }
        if collected.get("preferred_reattempt"):
            payload["preferred_reattempt"] = collected["preferred_reattempt"]
        collected["pending_action"] = "address_update"
        collected["payload"] = payload
        conv.collected_data = collected
        conv.state = "awaiting_confirmation"
        reply = confirmation_prompt(lang, "address_update", payload)
        _record_outbound(db, conv, reply)
        db.commit()
        return [reply]

    if ext.intent == "prepaid":
        conv.clarify_count = 0
        payload = {"mode": "prepaid"}
        collected["pending_action"] = "prepaid"
        collected["payload"] = payload
        conv.collected_data = collected
        conv.state = "awaiting_confirmation"
        reply = confirmation_prompt(lang, "prepaid", payload)
        _record_outbound(db, conv, reply)
        db.commit()
        return [reply]

    if ext.intent == "rto":
        conv.clarify_count = 0
        payload = {"reason": ext.rto_reason or "Customer confirmed RTO"}
        collected["pending_action"] = "rto"
        collected["payload"] = payload
        conv.collected_data = collected
        conv.state = "awaiting_confirmation"
        reply = confirmation_prompt(lang, "rto", payload)
        _record_outbound(db, conv, reply)
        db.commit()
        return [reply]

    # 8. Clarify / low-confidence HITL check
    # Only count genuinely ambiguous/unanswered turns — never penalize engaged customers asking questions
    if ext.confidence < 0.55:
        return _escalate_to_human(db, conv, reason="low_confidence", lang=lang)
    if ext.confidence < 0.75 or not safe_hint:
        conv.clarify_count += 1
        if conv.clarify_count >= 3:
            return _escalate_to_human(db, conv, reason="repeated_unclear_replies", lang=lang)

    if safe_hint and conv.state != "awaiting_confirmation":
        reply = safe_hint
    else:
        reply = clarify_reply(
            lang,
            state=conv.state,
            pending_action=collected.get("pending_action"),
            payload=collected.get("payload"),
            customer_text=text,
            brand=shipment.brand if shipment else "Dellivery",
            awb=conv.awb,
        )
    _record_outbound(db, conv, reply)
    db.commit()
    return [reply]


def send_due_reminder(
    db: Session,
    *,
    conversation_id: str,
    now_utc: datetime | None = None,
) -> str | None:
    """Send at most one reminder if customer has not replied and agent still owns chat."""
    now = _utcnow(now_utc)
    reminder = db.scalar(select(Reminder).where(Reminder.conversation_id == conversation_id))
    conv = db.scalar(select(Conversation).where(Conversation.id == conversation_id))
    if reminder is None or conv is None:
        return None
    if reminder.status != "scheduled":
        return None
    if conv.owner != "agent" or conv.state != "awaiting_customer":
        return None

    reminder.status = "sent"
    reminder.sent_at = now
    text = reminder_reply(conv.language, conv.awb)
    _record_outbound(db, conv, text, sender="agent")
    db.add(
        TimelineEvent(
            awb=conv.awb,
            conversation_id=conv.id,
            event_type="reminder_sent",
            actor="agent",
            summary="Sent one-time reminder to unresponsive customer",
        )
    )
    db.commit()
    return text
