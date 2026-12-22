"""Tests for TMSClient, PerKeyRateLimiter, write reconciliation, and NDR ingestion."""

import json

import httpx
import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session, sessionmaker

from app.db.base import Base
from app.db.models import ActionOperation, Conversation, NDREvent, Shipment, TimelineEvent
from app.services.ndr_ingestion import ingest_ndr_event, poll_and_ingest_ndrs
from app.services.tms_write_service import execute_tms_write
from app.tms.client import TMSClient
from app.tms.exceptions import TMSAuthError, TMSValidationError
from app.tms.rate_limiter import PerKeyRateLimiter


def make_db_session() -> Session:
    """Create an isolated in-memory SQLite session for unit tests."""
    engine = create_engine("sqlite:///:memory:", future=True)
    Base.metadata.create_all(engine)
    SessionMaker = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    return SessionMaker()


def test_per_key_rate_limiter_isolates_keys_and_throttles() -> None:
    """Verify per-key rate limiter throttles one key without blocking another."""
    now = [100.0]
    sleeps: list[float] = []

    def clock() -> float:
        return now[0]

    def sleeper(dt: float) -> None:
        sleeps.append(dt)
        now[0] += dt

    limiter = PerKeyRateLimiter(max_requests=2, window_seconds=10.0, clock=clock, sleeper=sleeper)
    limiter.acquire("key-a")
    limiter.acquire("key-a")
    # Different key should not be throttled
    limiter.acquire("key-b")
    assert sleeps == []

    # Third call on key-a must sleep until window expires
    limiter.acquire("key-a")
    assert len(sleeps) == 1
    assert sleeps[0] >= 9.9


def test_tms_pagination_retries_5xx_and_429() -> None:
    """Verify pagination across pages and retries on 500 and 429 Retry-After."""
    calls: list[tuple[str, str]] = []
    attempt_counter = {"page1": 0, "page2": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append((request.method, str(request.url)))
        if "page=1" in str(request.url):
            attempt_counter["page1"] += 1
            if attempt_counter["page1"] == 1:
                return httpx.Response(500, json={"error": "flaky"})
            return httpx.Response(
                200,
                json={"data": [{"ndr_id": "NDR1"}], "next_page": 2},
            )
        attempt_counter["page2"] += 1
        if attempt_counter["page2"] == 1:
            return httpx.Response(429, headers={"Retry-After": "1"})
        return httpx.Response(
            200,
            json={"data": [{"ndr_id": "NDR2"}], "next_page": None},
        )

    sleeps: list[float] = []
    client = TMSClient(
        base_url="https://tms.example",
        rate_limiter=PerKeyRateLimiter(max_requests=100, window_seconds=60.0),
        max_retries=3,
        backoff_base_seconds=0.01,
        transport=httpx.MockTransport(handler),
        sleeper=sleeps.append,
    )
    events = client.list_all_ndr_events("test-key")
    assert [e["ndr_id"] for e in events] == ["NDR1", "NDR2"]
    assert 1.0 in sleeps


def test_tms_does_not_retry_auth_or_validation_errors() -> None:
    """Verify 401 and 422 fail immediately without retries."""
    count = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        count["n"] += 1
        if "401" in str(request.url):
            return httpx.Response(401, json={"error": "unauthorized"})
        return httpx.Response(422, json={"error": "invalid"})

    client = TMSClient(
        base_url="https://tms.example",
        rate_limiter=PerKeyRateLimiter(max_requests=100, window_seconds=60.0),
        max_retries=3,
        transport=httpx.MockTransport(handler),
        sleeper=lambda _: None,
    )
    with pytest.raises(TMSAuthError):
        client.get_shipment("k", "401")
    assert count["n"] == 1

    with pytest.raises(TMSValidationError):
        client.get_shipment("k", "422")
    assert count["n"] == 2


def test_lost_write_response_reconciles_without_double_reschedule() -> None:
    """Verify lost write response reconciles via GET /shipments/{awb} with zero duplicate POSTs."""
    post_count = {"n": 0}
    get_count = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "POST" and request.url.path.endswith("/reattempt"):
            post_count["n"] += 1
            # Simulate server committing the write, then dropping the response
            raise httpx.ReadTimeout("response lost")
        if request.method == "GET" and request.url.path == "/v1/shipments/AWB100":
            get_count["n"] += 1
            return httpx.Response(
                200,
                json={
                    "awb": "AWB100",
                    "status": "REATTEMPT_SCHEDULED",
                    "next_attempt": {"date": "2026-12-23", "slot": "evening"},
                    "payment_mode": "COD",
                },
            )
        return httpx.Response(404)

    db = make_db_session()
    db.add(Shipment(awb="AWB100", brand="boAt", payment_mode="COD", cod_amount=500))
    conv = Conversation(id="conv-1", awb="AWB100", state="awaiting_confirmation")
    db.add(conv)
    db.commit()

    client = TMSClient(
        base_url="https://tms.example",
        rate_limiter=PerKeyRateLimiter(max_requests=100, window_seconds=60.0),
        transport=httpx.MockTransport(handler),
        sleeper=lambda _: None,
    )

    result = execute_tms_write(
        db,
        client,
        "test-key",
        conversation_id="conv-1",
        awb="AWB100",
        action_type="reattempt",
        payload={"date": "2026-12-23", "slot": "evening", "note": "customer confirmed"},
    )
    assert result["status"] == "verified"
    assert result["reconciled"] is True
    assert post_count["n"] == 1
    assert get_count["n"] == 1

    # Second call with identical payload must be a no-op
    result2 = execute_tms_write(
        db,
        client,
        "test-key",
        conversation_id="conv-1",
        awb="AWB100",
        action_type="reattempt",
        payload={"date": "2026-12-23", "slot": "evening", "note": "customer confirmed"},
    )
    assert result2["status"] == "verified"
    assert post_count["n"] == 1


def test_lost_write_response_retries_with_same_idempotency_key_when_not_applied() -> None:
    """Verify lost write retries with identical Idempotency-Key if TMS did not apply it."""
    idem_keys: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "POST" and request.url.path.endswith("/reattempt"):
            idem_keys.append(request.headers["Idempotency-Key"])
            if len(idem_keys) == 1:
                raise httpx.ReadTimeout("request lost before commit")
            body = json.loads(request.content.decode())
            return httpx.Response(
                200,
                json={
                    "awb": "AWB101",
                    "status": "REATTEMPT_SCHEDULED",
                    "next_attempt": {"date": body["date"], "slot": body["slot"]},
                },
            )
        if request.method == "GET" and request.url.path == "/v1/shipments/AWB101":
            return httpx.Response(200, json={"awb": "AWB101", "status": "NDR", "next_attempt": None})
        return httpx.Response(404)

    db = make_db_session()
    db.add(Shipment(awb="AWB101", brand="Plum", payment_mode="COD", cod_amount=400))
    db.add(Conversation(id="conv-2", awb="AWB101", state="awaiting_confirmation"))
    db.commit()

    client = TMSClient(
        base_url="https://tms.example",
        rate_limiter=PerKeyRateLimiter(max_requests=100, window_seconds=60.0),
        transport=httpx.MockTransport(handler),
        sleeper=lambda _: None,
    )

    result = execute_tms_write(
        db,
        client,
        "test-key",
        conversation_id="conv-2",
        awb="AWB101",
        action_type="reattempt",
        payload={"date": "2026-12-23", "slot": "morning", "note": "retry test"},
    )
    assert result["status"] == "verified"
    assert len(idem_keys) == 2
    assert idem_keys[0] == idem_keys[1]
    op = db.scalar(select(ActionOperation).where(ActionOperation.awb == "AWB101"))
    assert op is not None and op.status == "verified" and op.attempt_count == 2


def test_idempotent_ndr_ingestion() -> None:
    """Verify polling the same NDR twice does not create duplicate NDREvent or TimelineEvent."""
    sample_event = {
        "ndr_id": "NDR001",
        "awb": "AWB200",
        "brand": "Wakefit",
        "reason_code": "CUSTOMER_NOT_REACHABLE",
        "courier_remark": "Phone switched off",
        "attempt_no": 1,
        "attempted_at": "2026-12-22T07:00:00Z",
        "payment_mode": "COD",
        "cod_amount": 399,
        "customer": {"name": "Kavya", "phone": "9999999999", "preferred_language": "hi"},
        "address": {"line1": "108 Civil Lines", "city": "Mumbai", "pincode": "400013"},
        "items": [{"sku": "SKU1", "name": "Kurta", "qty": 1}],
    }

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"data": [sample_event], "next_page": None})

    db = make_db_session()
    client = TMSClient(
        base_url="https://tms.example",
        rate_limiter=PerKeyRateLimiter(max_requests=100, window_seconds=60.0),
        transport=httpx.MockTransport(handler),
    )

    first = poll_and_ingest_ndrs(db, client, "test-key")
    second = poll_and_ingest_ndrs(db, client, "test-key")
    assert first == {"fetched": 1, "inserted": 1, "skipped": 0}
    assert second == {"fetched": 1, "inserted": 0, "skipped": 1}

    assert db.scalar(select(func.count(NDREvent.id))) == 1
    assert db.scalar(select(func.count(TimelineEvent.id))) == 1
    # Verify raw phone is not stored on Shipment
    assert ingest_ndr_event(db, sample_event) is False
