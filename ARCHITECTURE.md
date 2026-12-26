# Dellivery NDR Rescue — Architecture

## 1. System Overview

Dellivery NDR Rescue uses a **single orchestrator + single LLM NLU parser + deterministic state machine** architecture. The LLM is scoped strictly to multilingual NLU/extraction under `json_schema`, while PostgreSQL and deterministic Python code enforce guardrails, state transitions, HITL escalation, business-rule validation, idempotency, and TMS write-backs.

```mermaid
flowchart LR
    TMS["Dellivery TMS API"] -->|"Paginated Poll + Webhook"| Ingest["NDR Ingestion"]
    Ingest --> Orch["Agent Orchestrator & State Machine"]
    Orch -->|"3-Layer Bounded Memory (4-Msg Window)"| NLU["LLM NLU (Strict json_schema, Static Prompt)"]
    NLU -->|"reply_hint + NLUExtraction"| Guard["Deterministic Guardrails (guardrails.py)"]
    Guard --> Orch
    Orch -->|"Dates, Slots, Pincodes, HITL"| Client["Centralized TMS Client (30 rpm/key, Idempotency-Key)"]
    Client -->|"Writes + GET /shipments/{awb} Reconcile"| TMS
    Orch --> DB["PostgreSQL (State, Operations, Reminders, Timeline)"]
    DB --> Ops["Ops Console & Chat SPA (Served by FastAPI at /)"]
    Eval["/api/eval/* (Env-Flag Gated)"] --> Orch
```

## 2. Core Components

1. **TMS Client (`backend/app/tms/`)**
   - Centralized `TMSClient` with `Authorization: Bearer <key>` and `Idempotency-Key` headers on all writes.
   - `PerKeyRateLimiter`: thread-safe sliding-window limiter enforcing **30 req/min per API key**.
   - Bounded exponential backoff + jitter on `5xx`, `429` (`Retry-After`), and read timeouts; fail-fast on `400`/`401`/`403`/`404`/`422`.
   - Raises `TMSAmbiguousWriteError` on write timeouts/lost responses so `tms_write_service.py` reconciles via `GET /v1/shipments/{awb}` before retrying with the **same** `Idempotency-Key`.

2. **NDR Ingestion & Reminders (`backend/app/services/`)**
   - `ndr_ingestion.py`: polls `GET /v1/ndr?status=open&page=1&per_page=50` until `next_page` is `null` (primary path, since webhooks can drop events) and supports `POST /api/webhooks/tms`. Deduplicates by `ndr_id` and hashes customer phones (`customer_hash`).
   - `reminder_worker.py`: Postgres-backed one-time reminder processor (`reminders` table has a unique constraint on `conversation_id`).

3. **3-Layer Bounded Memory, Guardrails & HITL (`backend/app/agent/`, `conversation_orchestrator.py`)**
   - **3-Layer Memory:** Sends a constant-size bundle per turn — (1) `working_state` (`collected_data`, `rejected_pincodes`, `rejected_dates`, `turn_count`), (2) rolling `context_summary` (capped at 300 chars via piggybacked `memory_note`), and (3) a **4-message** sliding window excluding the current `inbound.id`.
   - **Static Prefix Prompt & Strict `json_schema`:** `_STATIC_SYSTEM_PROMPT` stays 100% static for prompt prefix caching, using `response_format={"type": "json_schema", ..., "strict": True}` and a cached `OpenAI` client.
   - **Deterministic Guardrails (`guardrails.py`):** Blocks brand promises (EN/Hinglish/HI/TA), secrets, fabricated URLs/phone numbers, invented hourly ETAs, and premature "scheduled" claims; logs `guardrail_blocked` events.
   - **Deterministic State Machine:** `created → awaiting_customer → collecting_details → awaiting_confirmation → executing_action → resolved` (plus `needs_human`, `opted_out`, `closed_abusive`). Enforces IST dates (`today..+3 days`, no Sundays), discrete slots (`morning|afternoon|evening`), 6-digit + `GET /v1/pincodes/{pincode}`, multi-intent `address_update` + `preferred_reattempt` mention, and confirmation-before-write.
   - **HITL Escalation & Post-Resolution:** Escalates to human ops (`needs_human`, `owner="human"`) on explicit request, `confidence < 0.55`, `clarify_count >= 3` (only counting genuinely ambiguous turns), `guardrail_block_count >= 2`, `>= 3` invalid pincodes/dates, unrecoverable `TMSError`, or post-resolution change requests (recapping confirmed details without double-writing TMS).

4. **Single-URL Serving & Frontend (`backend/app/main.py`, `frontend/src/`)**
   - Multi-stage `Dockerfile` builds `frontend/dist` and serves it from FastAPI (`/`, `/assets`) alongside `/api/ops/*`, `/api/eval/*`, and `/health` on one origin.

## 3. Data Model (PostgreSQL)

- `shipments` — AWB, brand, COD amount, latest TMS status, city/pincode, `customer_hash`.
- `ndr_events` — `ndr_id` (unique), `reason_code`, `courier_remark`, `attempt_no`, `attempted_at`.
- `conversations` — state, language, owner (`agent`/`human`), outcome, `collected_data`, `context_summary`, `turn_count`, `clarify_count`, `guardrail_block_count`, `escalation_reason`, protected `tms_api_key_ref`, token & INR cost totals.
- `messages` — inbound/outbound messages with `redacted_content` and `turn_idempotency_key`.
- `action_operations` — deterministic `idempotency_key`, `payload_fingerprint`, status (`pending|verified|ambiguous|failed`), `attempt_count`.
- `reminders` — unique per `conversation_id` (`scheduled|sent|cancelled`).
- `timeline_events` — chronological per-AWB audit trail.
- `brand_configs` & `customer_preferences` — per-brand rules (10 pilot brands) and customer opt-out state.

## 4. Key Trade-Offs

- **PII Masking vs. `ADDRESS_ISSUE` Extraction:** Existing TMS phones/addresses are stripped from LLM prompts and logs, and phone numbers/emails are regex-redacted from inbound text before LLM calls. On `ADDRESS_ISSUE` turns, the customer's *new* address/landmark/pincode text is parsed for structured extraction, while full addresses, phones, and keys remain redacted in application logs.
- **Postgres-Backed Reminders vs. Redis/Celery:** Using PostgreSQL row constraints avoids extra queue brokers and keeps single-container deployment reliable.
- **Post-Resolution Human Escalation vs. Auto-Modify:** After `resolved`, change requests escalate to human ops with a clear recap instead of issuing a second TMS reschedule, preventing double-booked courier runs.
