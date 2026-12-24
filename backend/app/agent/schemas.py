"""Pydantic schemas for structured NLU output and agent state."""

from typing import Literal

from pydantic import BaseModel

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
    "clarify",
]


class NLUExtraction(BaseModel):
    """Structured NLU extraction for a single customer message."""

    language: LanguageCode = "en"
    intent: IntentType = "clarify"
    day_offset: int | None = None
    date_str: str | None = None
    slot: Literal["morning", "afternoon", "evening"] | None = None
    address_line1: str | None = None
    landmark: str | None = None
    city: str | None = None
    pincode: str | None = None
    rto_reason: str | None = None
    reply_hint: str | None = None
