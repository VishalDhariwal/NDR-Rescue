"""Deterministic business-rule validators for dates, slots, and pincodes."""

import re
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")
VALID_SLOTS = ("morning", "afternoon", "evening")
_PINCODE_RE = re.compile(r"^\d{6}$")


def ist_today(now_utc: datetime | None = None) -> date:
    """Return current calendar date in IST (Asia/Kolkata)."""
    ref = now_utc or datetime.now(UTC)
    if ref.tzinfo is None:
        ref = ref.replace(tzinfo=UTC)
    return ref.astimezone(IST).date()


def resolve_reattempt_date(
    *,
    day_offset: int | None = None,
    date_str: str | None = None,
    now_utc: datetime | None = None,
) -> tuple[bool, str | None, str | None]:
    """Validate re-attempt date (today to +3 days IST, no Sundays).

    Returns (is_valid, iso_date_str, error_reason).
    """
    today = ist_today(now_utc)
    target: date | None = None

    if day_offset is not None:
        if day_offset < 0 or day_offset > 3:
            return False, None, "date_out_of_range"
        target = today + timedelta(days=day_offset)
    elif date_str:
        try:
            target = date.fromisoformat(date_str)
        except ValueError:
            return False, None, "invalid_date_format"
        delta = (target - today).days
        if delta < 0 or delta > 3:
            return False, None, "date_out_of_range"
    else:
        return False, None, "missing_date"

    if target.weekday() == 6:  # Sunday
        return False, target.isoformat(), "sunday_not_allowed"

    return True, target.isoformat(), None


def next_valid_reattempt_date(
    from_date_str: str | None = None,
    now_utc: datetime | None = None,
) -> str:
    """Return the nearest valid non-Sunday date within today..+3 days IST."""
    today = ist_today(now_utc)
    start = date.fromisoformat(from_date_str) if from_date_str else today + timedelta(days=1)
    for step in range(4):
        cand = start + timedelta(days=step)
        if 0 <= (cand - today).days <= 3 and cand.weekday() != 6:
            return cand.isoformat()
    # Fallback: scan from today
    for step in range(4):
        cand = today + timedelta(days=step)
        if cand.weekday() != 6:
            return cand.isoformat()
    return today.isoformat()


def normalize_slot(slot: str | None) -> str | None:
    """Validate and normalize delivery slot to morning|afternoon|evening."""
    if not slot:
        return None
    s = slot.strip().lower()
    return s if s in VALID_SLOTS else None


def is_valid_pincode_format(pincode: str | None) -> bool:
    """Return True if pincode is exactly 6 digits."""
    if not pincode:
        return False
    return bool(_PINCODE_RE.match(pincode.strip()))
