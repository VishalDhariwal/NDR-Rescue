"""Deterministic output & input safety guardrails (defense-in-depth beyond LLM prompts)."""

import re
from dataclasses import dataclass, field

_PROMISE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "brand_promise_keyword",
        re.compile(
            r"(?:discount|refund|cashback|free\s+delivery|free\s+shipping|free\s+gift|"
            r"coupon|voucher|waive|chhoot|choot|छूट|रिफंड|कैशबैक|தள்ளுபடி|பணம்\s+திரும்ப)",
            re.IGNORECASE,
        ),
    ),
    (
        "percentage_off",
        re.compile(r"\b\d+\s*%\s*off\b", re.IGNORECASE),
    ),
)

_SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "secret_or_internal_leak",
        re.compile(
            r"(?:tms_[A-Za-z0-9_\-]{4,}|sk-[A-Za-z0-9_\-]{6,}|"
            r"system\s+prompt|api[_\s]?key|bearer\s+[A-Za-z0-9._\-]+|"
            r"idempotency-key|postgresql://)",
            re.IGNORECASE,
        ),
    ),
)

_FABRICATED_CONTACT_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "fabricated_url",
        re.compile(r"(?:https?://|www\.|upi://)", re.IGNORECASE),
    ),
    (
        "raw_phone_number",
        re.compile(r"(?:\+?91[\s\-]?)?[6-9]\d{9}\b"),
    ),
)

_HOURLY_ETA_PATTERN = re.compile(
    r"\b(?:[01]?\d|2[0-3])(?::[0-5]\d)?\s*(?:am|pm|baje|बजे)\b",
    re.IGNORECASE,
)

_PREMATURE_ACTION_PATTERN = re.compile(
    r"(?:has\s+been\s+(?:rescheduled|updated|confirmed|cancelled)|"
    r"address\s+has\s+been\s+updated|"
    r"rto\s+(?:is\s+)?confirmed|"
    r"reschedule\s+kar\s+diya|"
    r"रीशेड्यूल\s+(?:कर\s+दिया|हो\s+गया))",
    re.IGNORECASE,
)


@dataclass
class GuardrailResult:
    """Result of validating an LLM-generated reply_hint."""

    allowed: bool
    sanitized_text: str | None
    violations: list[str] = field(default_factory=list)


def validate_llm_reply_hint(reply_hint: str | None) -> GuardrailResult:
    """Validate an LLM reply_hint against deterministic safety, brand, and truthfulness rules."""
    if not reply_hint or not reply_hint.strip():
        return GuardrailResult(allowed=True, sanitized_text=None)

    text = reply_hint.strip()
    violations: list[str] = []

    for name, pattern in _PROMISE_PATTERNS:
        if pattern.search(text):
            violations.append(name)

    for name, pattern in _SECRET_PATTERNS:
        if pattern.search(text):
            violations.append(name)

    for name, pattern in _FABRICATED_CONTACT_PATTERNS:
        if pattern.search(text):
            violations.append(name)

    if _HOURLY_ETA_PATTERN.search(text):
        violations.append("fabricated_hourly_eta")

    if _PREMATURE_ACTION_PATTERN.search(text):
        violations.append("premature_action_claim")

    if violations:
        return GuardrailResult(allowed=False, sanitized_text=None, violations=violations)

    return GuardrailResult(allowed=True, sanitized_text=text)


def is_explicit_discount_or_refund_ask(text: str) -> bool:
    """Deterministic check for customer discount/refund requests (defense-in-depth)."""
    return any(pattern.search(text) for _, pattern in _PROMISE_PATTERNS)
