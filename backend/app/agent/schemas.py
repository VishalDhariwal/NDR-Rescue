"""Pydantic schemas and strict JSON schema for structured NLU output."""

from typing import Any, Literal

from pydantic import BaseModel, Field

LanguageCode = Literal["en", "hi", "hinglish", "ta"]
IntentType = Literal[
    "reattempt",
    "address_update",
    "prepaid",
    "rto",
    "opt_out",
    "abuse",
    "off_topic",
    "discount_or_refund_request",
    "confirm_yes",
    "confirm_no",
    "escalate_human",
    "clarify",
]


class NLUExtraction(BaseModel):
    """Structured NLU extraction for a single customer message."""

    language: LanguageCode = "en"
    intent: IntentType = "clarify"
    confidence: float = Field(default=0.9, ge=0.0, le=1.0)
    day_offset: int | None = None
    date_str: str | None = None
    slot: Literal["morning", "afternoon", "evening"] | None = None
    address_line1: str | None = None
    landmark: str | None = None
    city: str | None = None
    pincode: str | None = None
    rto_reason: str | None = None
    memory_note: str | None = None
    reply_hint: str | None = None


NLU_JSON_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "language": {"type": "string", "enum": ["en", "hi", "hinglish", "ta"]},
        "intent": {
            "type": "string",
            "enum": [
                "reattempt",
                "address_update",
                "prepaid",
                "rto",
                "opt_out",
                "abuse",
                "off_topic",
                "discount_or_refund_request",
                "confirm_yes",
                "confirm_no",
                "escalate_human",
                "clarify",
            ],
        },
        "confidence": {"type": "number"},
        "day_offset": {"type": ["integer", "null"]},
        "date_str": {"type": ["string", "null"]},
        "slot": {"type": ["string", "null"], "enum": ["morning", "afternoon", "evening", None]},
        "address_line1": {"type": ["string", "null"]},
        "landmark": {"type": ["string", "null"]},
        "city": {"type": ["string", "null"]},
        "pincode": {"type": ["string", "null"]},
        "rto_reason": {"type": ["string", "null"]},
        "memory_note": {"type": ["string", "null"]},
        "reply_hint": {"type": ["string", "null"]},
    },
    "required": [
        "language",
        "intent",
        "confidence",
        "day_offset",
        "date_str",
        "slot",
        "address_line1",
        "landmark",
        "city",
        "pincode",
        "rto_reason",
        "memory_note",
        "reply_hint",
    ],
}
