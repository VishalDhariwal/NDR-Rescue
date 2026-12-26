"""End-to-end tests for Eval API, Ops Console API, webhooks, and reminder worker."""

import json
from datetime import UTC, datetime, timedelta

import httpx
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import get_settings
from app.db.base import Base
from app.db.session import get_db
from app.deps import get_tms_client
from app.main import create_app
from app.services.reminder_worker import process_due_reminders
from app.tms.client import TMSClient
from app.tms.rate_limiter import PerKeyRateLimiter


def make_test_client(writes_log: list[tuple[str, dict]] | None = None) -> tuple[TestClient, sessionmaker]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(engine)
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    log = writes_log if writes_log is not None else []

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if request.method == "GET" and path == "/v1/ndr":
            awb = request.url.params.get("awb") or "AWB-EVAL-1"
            return httpx.Response(
                200,
                json={
                    "data": [
                        {
                            "ndr_id": f"NDR-{awb}",
                            "awb": awb,
                            "brand": "boAt",
                            "reason_code": "CUSTOMER_NOT_REACHABLE",
                            "courier_remark": "Phone switched off",
                            "attempt_no": 1,
                            "attempted_at": "2026-12-22T07:00:00Z",
                            "payment_mode": "COD",
                            "cod_amount": 649,
                            "customer": {
                                "name": "Ravi",
                                "phone": "9811112222",
                                "preferred_language": "en",
                            },
                            "address": {
                                "line1": "22 MG Road",
                                "city": "Bengaluru",
                                "pincode": "560001",
                            },
                        }
                    ],
                    "next_page": None,
                },
            )
        if request.method == "POST":
            body = json.loads(request.content.decode() or "{}")
            log.append((path, body))
            if path.endswith("/reattempt"):
                return httpx.Response(
                    200,
                    json={
                        "awb": "AWB-EVAL-1",
                        "status": "REATTEMPT_SCHEDULED",
                        "next_attempt": {"date": body["date"], "slot": body["slot"]},
                    },
                )
        return httpx.Response(404)

    mock_tms = TMSClient(
        base_url="https://tms.example",
        rate_limiter=PerKeyRateLimiter(max_requests=200, window_seconds=60.0),
        transport=httpx.MockTransport(handler),
    )

    app = create_app()

    def override_db() -> Session:
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_tms_client] = lambda: mock_tms
    return TestClient(app), TestingSessionLocal


def test_eval_api_end_to_end_with_synchronous_tms_write(monkeypatch) -> None:
    monkeypatch.setenv("ENABLE_EVAL_API", "true")
    get_settings.cache_clear()
    writes: list[tuple[str, dict]] = []
    client, _ = make_test_client(writes)

    start_resp = client.post(
        "/api/eval/conversations",
        json={"awb": "AWB-EVAL-1", "tms_api_key": "tms_eval_key"},
    )
    assert start_resp.status_code == 200
    body = start_resp.json()
    conv_id = body["conversation_id"]
    assert len(body["messages"]) == 1
    assert "text" in body["messages"][0]

    # Turn 1: provide a non-Sunday slot -> asks confirmation, no write yet
    from app.agent.validators import ist_today

    tomorrow_is_sun = (ist_today() + timedelta(days=1)).weekday() == 6
    slot_msg = (
        "Please deliver day after tomorrow evening"
        if tomorrow_is_sun
        else "Please deliver tomorrow evening"
    )
    m1 = client.post(
        f"/api/eval/conversations/{conv_id}/messages",
        json={"text": slot_msg},
    )
    assert m1.status_code == 200
    assert writes == []

    # Turn 2: confirm -> synchronous TMS write-back completes before response
    m2 = client.post(
        f"/api/eval/conversations/{conv_id}/messages",
        json={"text": "Yes, correct"},
    )
    assert m2.status_code == 200
    assert len(writes) == 1
    assert writes[0][0] == "/v1/shipments/AWB-EVAL-1/reattempt"
    get_settings.cache_clear()


def test_ops_console_metrics_takeover_webhook_brands_and_reminders(monkeypatch) -> None:
    monkeypatch.setenv("ENABLE_EVAL_API", "true")
    get_settings.cache_clear()
    client, SessionMaker = make_test_client()

    # Ingest via webhook
    wh = client.post(
        "/api/webhooks/tms",
        json={
            "ndr_id": "NDR-WH-1",
            "awb": "AWB-WH-1",
            "brand": "Wakefit",
            "reason_code": "COD_NOT_READY",
            "courier_remark": "No cash",
            "attempt_no": 1,
            "payment_mode": "COD",
            "cod_amount": 999,
            "customer": {"name": "Asha", "phone": "9822223333", "preferred_language": "en"},
            "address": {"line1": "11 Park St", "city": "Mumbai", "pincode": "400001"},
        },
    )
    assert wh.status_code == 200 and wh.json()["inserted"] is True

    # Start eval chat on AWB-EVAL-1 and test human takeover + handback
    start = client.post(
        "/api/eval/conversations",
        json={"awb": "AWB-EVAL-1", "tms_api_key": "tms_k"},
    ).json()
    cid = start["conversation_id"]

    assert client.post(f"/api/ops/conversations/{cid}/takeover").json()["owner"] == "human"
    assert (
        client.post(
            f"/api/ops/conversations/{cid}/human-message",
            json={"text": "Hi, Ritu from ops here!"},
        ).status_code
        == 200
    )
    assert client.post(f"/api/ops/conversations/{cid}/handback").json()["owner"] == "agent"

    # Verify reminder worker fires once when due
    with SessionMaker() as db:
        sent = process_due_reminders(db, now_utc=datetime.now(UTC) + timedelta(minutes=35))
        assert sent == 1
        assert process_due_reminders(db, now_utc=datetime.now(UTC) + timedelta(minutes=60)) == 0

    # Verify list, detail, metrics, and brands
    lst = client.get("/api/ops/shipments").json()
    assert lst["count"] == 2
    det = client.get("/api/ops/shipments/AWB-EVAL-1").json()
    assert len(det["timeline"]) >= 3
    metrics = client.get("/api/ops/metrics").json()
    assert metrics["total_shipments"] == 2
    assert metrics["contacted"] >= 1
    brands = client.get("/api/ops/brands").json()
    assert len(brands["items"]) == 10
    get_settings.cache_clear()
