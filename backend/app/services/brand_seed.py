"""Seed per-brand configurations for the 10 pilot brands."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import BrandConfig

PILOT_BRANDS = [
    "The Souled Store",
    "Bombay Shaving Co",
    "boAt",
    "Lenskart Lite",
    "Sugar Cosmetics",
    "Snitch",
    "Wakefit",
    "Bewakoof",
    "Plum",
    "Mamaearth",
]


def seed_brand_configs(db: Session) -> int:
    """Idempotently seed brand_configs for all 10 pilot brands."""
    created = 0
    for name in PILOT_BRANDS:
        existing = db.scalar(select(BrandConfig).where(BrandConfig.brand_name == name))
        if existing is None:
            db.add(BrandConfig(brand_name=name))
            created += 1
    if created:
        db.commit()
    return created
