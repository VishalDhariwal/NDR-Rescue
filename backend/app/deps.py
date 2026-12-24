"""Shared application dependencies (centralized TMSClient & rate limiter)."""

from functools import lru_cache

from app.config import get_settings
from app.tms.client import TMSClient
from app.tms.rate_limiter import PerKeyRateLimiter


@lru_cache
def get_rate_limiter() -> PerKeyRateLimiter:
    """Return process-wide per-API-key rate limiter."""
    settings = get_settings()
    return PerKeyRateLimiter(
        max_requests=settings.tms_rate_limit_per_min,
        window_seconds=60.0,
    )


@lru_cache
def get_tms_client() -> TMSClient:
    """Return shared TMSClient instance."""
    settings = get_settings()
    return TMSClient(
        base_url=settings.tms_base_url,
        timeout_seconds=settings.tms_timeout_seconds,
        rate_limiter=get_rate_limiter(),
    )
