# Dellivery NDR Rescue — Architecture

## 1. System Overview

Dellivery NDR Rescue uses a **single orchestrator + single conversation agent + deterministic state machine** architecture. The LLM is scoped strictly to multilingual NLU/extraction, while PostgreSQL and deterministic backend code own all state transitions, business-rule validation, idempotency, and TMS write-backs.

```mermaid
flowchart LR
    TMS["Dellivery TMS API"] -->|"Paginated Poll + Webhook"| Ingest["NDR Ingestion"]
    Ingest --> Orch["Agent Orchestrator & State Machine"]
    Orch -->|"PII-Masked Prompt"| NLU["Multilingual NLU (EN / HI / Hinglish / TA)"]
    Orch -->|"Validates Dates, Slots, Pincodes"| Client["Centralized TMS Client (30 rpm/key, Idempotency-Key)"]
    Client -->|"Writes + GET /shipments/{awb} Reconcile"| TMS
    Orch --> DB["PostgreSQL (State, Operations, Reminders, Timeline)"]
    DB --> Ops["Ops Console & WhatsApp-Style Chat (React)"]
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

3. **Agent & Orchestrator (`backend/app/agent/`, `conversation_orchestrator.py`)**
   - Deterministic state machine: `created → awaiting_customer → collecting_details → awaiting_confirmation → executing_action → resolved` (plus `needs_human`, `opted_out`, `closed_abusive`, `closed_refused`).
   - Enforces **confirmation-before-write** for `reattempt`, `address_update`, `prepaid`, and `rto`.
   - Validates IST dates (`today` to `+3 days`, no Sundays), discrete slots (`morning|afternoon|evening`), and 6-digit pincode + `GET /v1/pincodes/{pincode}` serviceability.
   - Enforces `no_promise`, `close_politely`, off-topic `redirect`, immediate `STOP` → `POST /opt-out` + cross-shipment suppression, and backend-enforced human takeover locks.

4. **Frontend (`frontend/src/`)**
   - React + TypeScript + Tailwind CSS Ops Console with live metrics, multi-filter shipment list, WhatsApp-style chat view, timeline, TMS operation history, human takeover/handback, and Brand Configs view.

## 3. Data Model (PostgreSQL)

- `shipments` — AWB, brand, COD amount, latest TMS status, city/pincode, `customer_hash`.
- `ndr_events` — `ndr_id` (unique), `reason_code`, `courier_remark`, `attempt_no`, `attempted_at`.
- `conversations` — state, language, owner (`agent`/`human`), outcome, `collected_data`, protected `tms_api_key_ref`, token & INR cost totals.
- `messages` — inbound/outbound messages with `redacted_content` and `turn_idempotency_key`.
- `action_operations` — deterministic `idempotency_key`, `payload_fingerprint`, status (`pending|verified|ambiguous|failed`), `attempt_count`.
- `reminders` — unique per `conversation_id` (`scheduled|sent|cancelled`).
- `timeline_events` — chronological per-AWB audit trail.
- `brand_configs` & `customer_preferences` — per-brand rules (10 pilot brands) and customer opt-out state.

## 4. Key Trade-Offs

- **PII Masking vs. `ADDRESS_ISSUE` Extraction:** Existing TMS phones/addresses are stripped from LLM prompts and logs, and phone numbers/emails are regex-redacted from inbound text before LLM calls. On `ADDRESS_ISSUE` turns, the customer's *new* address/landmark/pincode text is parsed for structured extraction, while full addresses, phones, and keys remain redacted in application logs.
- **Postgres-Backed Reminders vs. Redis/Celery:** Using PostgreSQL row constraints avoids extra queue brokers and keeps deployment reliable for a 5-day pilot.
- **Scheduled Re-attempts vs. Confirmed Rescues:** The dashboard reports both separately because the TMS sandbox does not simulate subsequent courier delivery completion.
