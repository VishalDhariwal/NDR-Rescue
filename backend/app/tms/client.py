"""Centralized HTTP client for the Dellivery TMS API."""

import logging
import random
import time
import uuid
from collections.abc import Callable
from typing import Any

import httpx

from app.tms.exceptions import (
    TMSAmbiguousWriteError,
    TMSAuthError,
    TMSError,
    TMSRateLimitError,
    TMSRetryableError,
    TMSValidationError,
)
from app.tms.rate_limiter import PerKeyRateLimiter

logger = logging.getLogger(__name__)


class TMSClient:
    """Resilient, rate-limited, idempotent client for Dellivery TMS."""

    def __init__(
        self,
        base_url: str,
        timeout_seconds: float = 10.0,
        rate_limiter: PerKeyRateLimiter | None = None,
        max_retries: int = 3,
        backoff_base_seconds: float = 0.5,
        transport: httpx.BaseTransport | None = None,
        sleeper: Callable[[float], None] = time.sleep,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds
        self.rate_limiter = rate_limiter or PerKeyRateLimiter()
        self.max_retries = max_retries
        self.backoff_base_seconds = backoff_base_seconds
        self._sleeper = sleeper
        self._client = httpx.Client(
            base_url=self.base_url,
            timeout=self.timeout_seconds,
            transport=transport,
        )

    def close(self) -> None:
        """Close underlying HTTPX client."""
        self._client.close()

    def _compute_backoff(self, attempt: int, retry_after: float | None = None) -> float:
        if retry_after is not None and retry_after > 0:
            return min(retry_after, 60.0)
        base = self.backoff_base_seconds * (2**attempt)
        jitter = random.uniform(0.0, base * 0.25)
        return min(base + jitter, 30.0)

    def _request(
        self,
        method: str,
        path: str,
        api_key: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        is_write: bool = False,
    ) -> dict[str, Any]:
        correlation_id = str(uuid.uuid4())[:8]
        headers: dict[str, str] = {
            "Authorization": f"Bearer {api_key}",
            "X-Correlation-ID": correlation_id,
        }
        if idempotency_key is not None:
            headers["Idempotency-Key"] = idempotency_key

        last_exc: Exception | None = None
        for attempt in range(self.max_retries + 1):
            self.rate_limiter.acquire(api_key)
            start = time.monotonic()
            try:
                response = self._client.request(
                    method=method,
                    url=path,
                    params=params,
                    json=json_body,
                    headers=headers,
                )
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                elapsed_ms = int((time.monotonic() - start) * 1000)
                logger.warning(
                    "tms_transport_error corr=%s method=%s path=%s attempt=%d elapsed_ms=%d err=%s",
                    correlation_id,
                    method,
                    path,
                    attempt,
                    elapsed_ms,
                    type(exc).__name__,
                )
                if is_write:
                    raise TMSAmbiguousWriteError(
                        f"Write response ambiguous after {type(exc).__name__}"
                    ) from exc
                last_exc = TMSRetryableError(f"Transport error: {type(exc).__name__}")
                if attempt < self.max_retries:
                    self._sleeper(self._compute_backoff(attempt))
                    continue
                raise last_exc from exc

            elapsed_ms = int((time.monotonic() - start) * 1000)
            status = response.status_code
            logger.info(
                "tms_http corr=%s method=%s path=%s status=%d attempt=%d elapsed_ms=%d",
                correlation_id,
                method,
                path,
                status,
                attempt,
                elapsed_ms,
            )

            if 200 <= status < 300:
                return response.json() if response.content else {}

            if status in (401, 403):
                raise TMSAuthError(f"TMS auth failed ({status})", status_code=status)

            if status in (400, 404, 422):
                raise TMSValidationError(
                    f"TMS validation error ({status}): {response.text[:200]}",
                    status_code=status,
                )

            if status == 429:
                raw_retry = response.headers.get("Retry-After")
                retry_after = float(raw_retry) if raw_retry and raw_retry.isdigit() else None
                last_exc = TMSRateLimitError(
                    "TMS rate limit exceeded (429)",
                    retry_after=retry_after,
                    status_code=429,
                )
                if attempt < self.max_retries:
                    self._sleeper(self._compute_backoff(attempt, retry_after=retry_after))
                    continue
                raise last_exc

            if status >= 500:
                last_exc = TMSRetryableError(f"TMS server error ({status})", status_code=status)
                if attempt < self.max_retries:
                    self._sleeper(self._compute_backoff(attempt))
                    continue
                raise last_exc

            raise TMSError(f"Unexpected TMS status ({status})", status_code=status)

        raise last_exc or TMSError("TMS request failed")

    # ---- Read operations ----

    def list_ndr_events(
        self,
        api_key: str,
        *,
        status: str = "open",
        page: int = 1,
        per_page: int = 50,
        awb: str | None = None,
    ) -> dict[str, Any]:
        """Fetch one page of NDR events."""
        params: dict[str, Any] = {"status": status, "page": page, "per_page": per_page}
        if awb:
            params["awb"] = awb
        return self._request("GET", "/v1/ndr", api_key, params=params)

    def list_all_ndr_events(
        self,
        api_key: str,
        *,
        status: str = "open",
        per_page: int = 50,
        max_pages: int = 200,
    ) -> list[dict[str, Any]]:
        """Fetch all paginated NDR events until next_page is null."""
        all_events: list[dict[str, Any]] = []
        page = 1
        for _ in range(max_pages):
            payload = self.list_ndr_events(
                api_key, status=status, page=page, per_page=per_page
            )
            items = payload.get("data") or []
            all_events.extend(items)
            next_page = payload.get("next_page")
            if not next_page:
                break
            page = int(next_page)
        return all_events

    def get_shipment(self, api_key: str, awb: str) -> dict[str, Any]:
        """Fetch current shipment state and timeline."""
        return self._request("GET", f"/v1/shipments/{awb}", api_key)

    def check_pincode(self, api_key: str, pincode: str) -> dict[str, Any]:
        """Check pincode validity and serviceability."""
        return self._request("GET", f"/v1/pincodes/{pincode}", api_key)

    # ---- Idempotent write operations ----

    def schedule_reattempt(
        self,
        api_key: str,
        awb: str,
        *,
        date: str,
        slot: str,
        note: str,
        idempotency_key: str,
    ) -> dict[str, Any]:
        """Schedule a delivery re-attempt."""
        return self._request(
            "POST",
            f"/v1/shipments/{awb}/reattempt",
            api_key,
            json_body={"date": date, "slot": slot, "note": note},
            idempotency_key=idempotency_key,
            is_write=True,
        )

    def update_address(
        self,
        api_key: str,
        awb: str,
        *,
        line1: str,
        landmark: str,
        city: str,
        pincode: str,
        idempotency_key: str,
    ) -> dict[str, Any]:
        """Update shipment delivery address."""
        return self._request(
            "POST",
            f"/v1/shipments/{awb}/address",
            api_key,
            json_body={
                "line1": line1,
                "landmark": landmark,
                "city": city,
                "pincode": pincode,
            },
            idempotency_key=idempotency_key,
            is_write=True,
        )

    def switch_to_prepaid(
        self,
        api_key: str,
        awb: str,
        *,
        idempotency_key: str,
    ) -> dict[str, Any]:
        """Switch COD shipment to prepaid."""
        return self._request(
            "POST",
            f"/v1/shipments/{awb}/payment-mode",
            api_key,
            json_body={"mode": "prepaid"},
            idempotency_key=idempotency_key,
            is_write=True,
        )

    def confirm_rto(
        self,
        api_key: str,
        awb: str,
        *,
        reason: str,
        idempotency_key: str,
    ) -> dict[str, Any]:
        """Confirm Return to Origin."""
        return self._request(
            "POST",
            f"/v1/shipments/{awb}/rto",
            api_key,
            json_body={"reason": reason},
            idempotency_key=idempotency_key,
            is_write=True,
        )

    def opt_out(
        self,
        api_key: str,
        awb: str,
        *,
        idempotency_key: str,
    ) -> dict[str, Any]:
        """Record customer STOP opt-out in TMS."""
        return self._request(
            "POST",
            f"/v1/shipments/{awb}/opt-out",
            api_key,
            json_body={},
            idempotency_key=idempotency_key,
            is_write=True,
        )
