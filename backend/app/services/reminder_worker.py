"""Background reminder processor backed by PostgreSQL."""

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Reminder
from app.services.conversation_orchestrator import send_due_reminder


def process_due_reminders(db: Session, *, now_utc: datetime | None = None) -> int:
    """Send all due one-time reminders. Returns count of reminders sent."""
    now = now_utc or datetime.now(UTC)
    due = db.scalars(
        select(Reminder)
        .where(Reminder.status == "scheduled", Reminder.scheduled_at <= now)
        .order_by(Reminder.scheduled_at)
    ).all()

    sent_count = 0
    for rem in due:
        text = send_due_reminder(db, conversation_id=rem.conversation_id, now_utc=now)
        if text is not None:
            sent_count += 1
    return sent_count
