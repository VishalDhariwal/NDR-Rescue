"""Typed exceptions for TMS client operations."""


class TMSError(Exception):
    """Base exception for all TMS client errors."""

    def __init__(self, message: str, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class TMSAuthError(TMSError):
    """Raised on 401/403 authentication or authorization failures (non-retryable)."""


class TMSValidationError(TMSError):
    """Raised on 400/404/422 client validation errors (non-retryable)."""


class TMSRetryableError(TMSError):
    """Raised on transient 5xx or transport errors."""


class TMSRateLimitError(TMSRetryableError):
    """Raised on HTTP 429 with optional Retry-After seconds."""

    def __init__(
        self,
        message: str,
        retry_after: float | None = None,
        status_code: int = 429,
    ) -> None:
        super().__init__(message, status_code=status_code)
        self.retry_after = retry_after


class TMSAmbiguousWriteError(TMSError):
    """Raised when a write request times out or loses its response."""
