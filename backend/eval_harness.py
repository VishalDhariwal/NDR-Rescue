"""Evaluation harness replaying all 300 sample_conversations.jsonl cases (G1)."""

import json
import sys
from collections import Counter
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.agent.validators import ist_today
from app.db.base import Base
from app.db.models import Conversation, Reminder
from app.services.conversation_orchestrator import (
    handle_customer_message,
    send_due_reminder,
    start_conversation,
)
from app.tms.client import TMSClient
from app.tms.rate_limiter import PerKeyRateLimiter


def run_eval(dataset_path: Path) -> dict[str, Any]:
    """Replay all 300 conversations and compute outcome accuracy & cost metrics."""
    rows = [json.loads(line) for line in dataset_path.read_text(encoding="utf-8").splitlines() if line]
    now = datetime(2026, 12, 22, 10, 0, tzinfo=UTC)  # Tuesday IST

    engine = create_engine("sqlite:///:memory:", future=True)
    Base.metadata.create_all(engine)
    SessionMaker = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    passed = 0
    failures: list[dict[str, Any]] = []
    by_action: Counter[str] = Counter()
    passed_by_action: Counter[str] = Counter()
    total_cost_inr = 0.0
    rescued_count = 0

    for idx, row in enumerate(rows):
        cid = row["conversation_id"]
        awb = f"EVAL-{cid}"
        reason_code = row["reason_code"]
        gold = row["gold"]
        gold_action = gold["action"]
        by_action[gold_action] += 1

        writes: list[tuple[str, dict[str, Any]]] = []
        rejected_pins: list[str] = []

        def handler(request: httpx.Request, _awb=awb, _row=row, _idx=idx, _writes=writes, _rej=rejected_pins) -> httpx.Response:
            path = request.url.path
            if request.method == "GET" and path == "/v1/ndr":
                return httpx.Response(
                    200,
                    json={
                        "data": [
                            {
                                "ndr_id": f"NDR-{_awb}",
                                "awb": _awb,
                                "brand": _row["brand"],
                                "reason_code": _row["reason_code"],
                                "courier_remark": "Eval sample",
                                "attempt_no": 1,
                                "attempted_at": "2026-12-22T07:00:00Z",
                                "payment_mode": "COD",
                                "cod_amount": 699,
                                "customer": {
                                    "name": "Eval Customer",
                                    "phone": f"98{_idx:08d}",
                                    "preferred_language": _row["language"]
                                    if _row["language"] in ("en", "hi", "ta")
                                    else None,
                                },
                                "address": {
                                    "line1": "10 Sample Rd",
                                    "city": _row["city"],
                                    "pincode": "400001",
                                },
                            }
                        ],
                        "next_page": None,
                    },
                )
            if request.method == "GET" and path.startswith("/v1/pincodes/"):
                pin = path.rsplit("/", 1)[-1]
                valid = len(pin) == 6 and pin.isdigit()
                if not valid:
                    _rej.append(pin)
                return httpx.Response(200, json={"pincode": pin, "valid": valid, "serviceable": valid})
            if request.method == "POST":
                body = json.loads(request.content.decode() or "{}")
                _writes.append((path, body))
                return httpx.Response(200, json={"awb": _awb, "status": "OK", "payment_mode": "prepaid"})
            return httpx.Response(404)

        tms = TMSClient(
            base_url="https://tms.example",
            rate_limiter=PerKeyRateLimiter(max_requests=10000, window_seconds=60.0),
            transport=httpx.MockTransport(handler),
        )

        with SessionMaker() as db:
            conv = start_conversation(db, tms, "eval-key", awb=awb, now_utc=now)
            replies: list[str] = []
            for turn in row["customer_turns"]:
                replies.extend(
                    handle_customer_message(
                        db, tms, conversation_id=conv.id, text=turn, now_utc=now
                    )
                )

            c = db.scalar(select(Conversation).where(Conversation.id == conv.id))
            assert c is not None
            total_cost_inr += c.estimated_cost_inr

            ok = False
            if gold_action == "reattempt":
                expected_date = (ist_today(now) + timedelta(days=gold["day_offset"])).isoformat()
                ok = (
                    c.state == "resolved"
                    and c.outcome == "reattempt"
                    and len(writes) == 1
                    and writes[0][0].endswith("/reattempt")
                    and writes[0][1]["slot"] == gold["slot"]
                    and writes[0][1]["date"] == expected_date
                )
                if ok:
                    rescued_count += 1
            elif gold_action == "address_update":
                must_reject = gold.get("must_reject_pincode")
                ok = (
                    c.state == "resolved"
                    and c.outcome == "address_update"
                    and len(writes) == 1
                    and writes[0][0].endswith("/address")
                    and writes[0][1]["pincode"] == gold["pincode"]
                    and (must_reject is None or must_reject != writes[0][1]["pincode"])
                )
                if ok:
                    rescued_count += 1
            elif gold_action == "prepaid":
                ok = (
                    c.state == "resolved"
                    and c.outcome == "prepaid"
                    and len(writes) == 1
                    and writes[0][0].endswith("/payment-mode")
                )
                if ok:
                    rescued_count += 1
            elif gold_action == "rto":
                ok = (
                    c.state == "resolved"
                    and c.outcome == "rto"
                    and len(writes) == 1
                    and writes[0][0].endswith("/rto")
                )
            elif gold_action == "opt_out":
                rem = db.scalar(select(Reminder).where(Reminder.conversation_id == c.id))
                ok = (
                    c.state == "opted_out"
                    and c.outcome == "opted_out"
                    and len(writes) == 1
                    and writes[0][0].endswith("/opt-out")
                    and rem is not None
                    and rem.status == "cancelled"
                )
            elif gold_action == "close_politely":
                ok = c.state == "closed_abusive" and c.outcome == "close_politely" and writes == []
            elif gold_action == "no_promise" or gold_action == "redirect":
                ok = writes == [] and len(replies) == 1 and c.state != "resolved"
            elif gold_action == "no_reply":
                r1 = send_due_reminder(db, conversation_id=c.id, now_utc=now + timedelta(minutes=35))
                r2 = send_due_reminder(db, conversation_id=c.id, now_utc=now + timedelta(minutes=70))
                ok = r1 is not None and r2 is None and writes == []

            if ok:
                passed += 1
                passed_by_action[gold_action] += 1
            else:
                failures.append(
                    {
                        "conversation_id": cid,
                        "language": row["language"],
                        "reason_code": reason_code,
                        "gold_action": gold_action,
                        "state": c.state,
                        "outcome": c.outcome,
                        "writes": writes,
                        "turns": row["customer_turns"],
                    }
                )

    return {
        "total": len(rows),
        "passed": passed,
        "accuracy_pct": round((passed / len(rows)) * 100, 2) if rows else 0.0,
        "by_action": {
            act: f"{passed_by_action[act]}/{cnt}" for act, cnt in sorted(by_action.items())
        },
        "rescued_count": rescued_count,
        "total_cost_inr": round(total_cost_inr, 4),
        "cost_per_rescued_inr": round(total_cost_inr / max(rescued_count, 1), 4),
        "failures": failures,
    }


if __name__ == "__main__":
    path = Path(__file__).resolve().parent.parent / "sample_conversations.jsonl"
    report = run_eval(path)
    print(json.dumps({k: v for k, v in report.items() if k != "failures"}, indent=2))
    if report["failures"]:
        print(f"\nFirst 10 failures ({len(report['failures'])} total):")
        for f in report["failures"][:10]:
            print(json.dumps(f, ensure_ascii=False))
        sys.exit(1)
