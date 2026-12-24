"""PII masking for LLM prompts and redaction for application logs."""

import re

_PHONE_RE = re.compile(r"(?:\+?91[\s\-]?)?[6-9]\d{9}\b")
_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
_API_KEY_RE = re.compile(r"\b(?:tms|sk)_[A-Za-z0-9_\-]{6,}\b")


def mask_pii_for_prompt(text: str) -> str:
    """Mask phone numbers, emails, and API keys before sending text to an LLM."""
    masked = _PHONE_RE.sub("[PHONE]", text)
    masked = _EMAIL_RE.sub("[EMAIL]", masked)
    masked = _API_KEY_RE.sub("[REDACTED_KEY]", masked)
    return masked


def redact_for_logs(text: str) -> str:
    """Redact PII and credentials before writing to application logs."""
    return mask_pii_for_prompt(text)
