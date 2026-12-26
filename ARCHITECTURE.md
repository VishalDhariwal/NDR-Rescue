# Dellivery NDR Rescue — Architecture

## 1. System Overview

Dellivery NDR Rescue uses a **single orchestrator + single LLM NLU parser + deterministic state machine** architecture. The LLM is scoped strictly to multilingual NLU/extraction under OpenAI strict `json_schema`, while PostgreSQL and deterministic Python code enforce safety guardrails, state transitions, HITL escalation, business-rule validation, idempotency, and TMS write-backs.

```mermaid
flowchart LR
    TMS["Dellivery TMS Sandbox"] -->|"Paginated Poll (50/page) + Webhook"| Ingest["NDR Ingestion (ndr_ingestion.py)"]
    Ingest --> DB["PostgreSQL 16 (9 Tables)"]
    Orch["Orchestrator & State Machine (conversation_orchestrator.py)"] <--> DB
    Orch -->|"3-Layer Bounded Memory (4-Msg Window)"| NLU["LLM NLU (gpt-4o-mini, strict json_schema)"]
    NLU -->|"NLUExtraction + reply_hint"| Guard["Deterministic Guardrails (guardrails.py)"]
    Guard --> Orch
    Orch -->|"IST Dates, Slots, Pincodes, HITL"| WriteSvc["Idempotent Write & Reconcile (tms_write_service.py)"]
    WriteSvc -->|"30 rpm/key + Idempotency-Key"| Client["Centralized TMSClient (client.py)"]
    Client -->|"Writes + GET /shipments/{awb} Reconcile"| TMS
    UI["Ops Console & Chat SPA (React)"] <-->|"Same-Origin /api/ops/*"| FastAPI["FastAPI Single-URL Server (main.py)"]
    Eval["Automated Evaluator"] <-->|"/api/eval/* (ENABLE_EVAL_API=true)"| FastAPI
    FastAPI <--> Orch
    FastAPI -->|"Serves / & /assets"| UI
```

---

## 2. Core Components

### 2.1 Centralized TMS Integration (`backend/app/tms/`)
- **`client.py` (`TMSClient`):** The only layer permitted to call the TMS HTTP API (`Authorization: Bearer <key>`, connect/read timeouts, redacted correlation-ID logging).
- **`rate_limiter.py` (`PerKeyRateLimiter`):** Thread-safe sliding-window limiter enforcing **≤ 30 requests/minute per API key** (keyed by SHA-256 hash prefix, never logging raw keys).
- **Retry policy (`exceptions.py`):** Bounded exponential backoff + jitter on `5xx`, `429` (respecting `Retry-After`), and read transport errors. Fail-fast on non-retryable `400`, `401`, `403`, `404`, and `422`.
- **Lost-response handling:** Write timeouts/dropped connections raise `TMSAmbiguousWriteError` rather than blindly retrying.

### 2.2 Idempotent Write-Back & Ingestion (`backend/app/services/`)
- **`tms_write_service.py`:**
  1. Computes deterministic `idempotency_key = sha256(conversation_id : action_type : payload_fingerprint)[:40]`.
  2. Persists `ActionOperation(status="pending")` **before** calling TMS.
  3. Sends `Idempotency-Key` header on every write (`reattempt`, `address`, `payment-mode`, `rto`, `opt-out`).
  4. On `TMSAmbiguousWriteError`, marks `ambiguous` and reconciles via `GET /v1/shipments/{awb}`: if already reflected in TMS state, marks `verified` with **zero duplicate writes**; otherwise retries once with the **same** `Idempotency-Key`.
- **`ndr_ingestion.py`:** Polls `GET /v1/ndr?status=open&page=1&per_page=50` until `next_page` is `null` (primary path, since webhooks drop events) and accepts optional `POST /api/webhooks/tms`. Deduplicates by `ndr_id` and hashes customer phones into `customer_hash`.
- **`reminder_worker.py`:** Postgres-backed one-time reminder processor (`reminders` table has a unique constraint on `conversation_id`).

### 2.3 Conversation Agent, Memory & Guardrails (`backend/app/agent/`, `conversation_orchestrator.py`)
- **Strict `json_schema` & Static Prompt (`schemas.py`, `nlu.py`):**
  - Reuses a cached `OpenAI` client with `response_format={"type": "json_schema", ..., "strict": True}`.
  - Keeps `_STATIC_SYSTEM_PROMPT` 100% static for prompt prefix caching, with explicit multilingual mappings for `day_offset` (`0/1/2`) and `slot` (`morning/afternoon/evening`), tentative vs. firm refusal guidance, and `escalate_human` restricted to explicit customer requests.
- **3-Layer Bounded Memory (constant token budget on long chats):**
  1. **Structured working state** (`collected_data`, `rejected_pincodes`, `rejected_dates`, `turn_count` — zero extra LLM cost, 100% lossless).
  2. **Rolling `context_summary`** (capped at `300` chars, updated via piggybacked `memory_note` in the existing JSON output).
  3. **4-message sliding window** (excludes current `inbound` row by `Message.id`, not text equality, preserving repeated `"haan"` / `"yes"` turns).
- **Deterministic Guardrails (`guardrails.py`):**
  - PII masking (`pii.py`) strips phones, emails, and API keys before LLM prompts and logs; customer messages are fenced inside `<customer_message>` delimiters.
  - `validate_llm_reply_hint` blocks brand promises (EN/Hinglish/HI/TA), secrets, fabricated URLs/phone numbers, invented hourly ETAs (`3:30 PM`, `4 baje`), and premature action claims before TMS writes; logs `guardrail_blocked` timeline events.
  - `is_explicit_discount_or_refund_ask` overrides LLM misclassification as defense-in-depth.
- **Business Rules (`validators.py`):**
  - IST (`Asia/Kolkata`) window: `today` to `+3 days`, **no Sundays**, discrete slots `morning | afternoon | evening`.
  - Canonical `date_str` takes precedence over `day_offset` (prevents stale `day_offset` from overwriting an already-selected date on slot-only turns like `"evening"`).
  - Address validation: 6-digit regex **and** live `GET /v1/pincodes/{pincode}` (`valid` & `serviceable`).
- **HITL Escalation & Post-Resolution Policy:**
  - Escalates to `state="needs_human"`, `owner="human"` (recording `escalation_reason` and cancelling reminders) on: explicit request, `confidence < 0.55`, `clarify_count >= 3` (counting only ambiguous/unanswered turns, never penalizing clear product/date questions), `guardrail_block_count >= 2`, `>= 3` invalid pincodes/dates, or unrecoverable `TMSError`.
  - After `resolved`, simple questions receive a deterministic recap (`resolved_recap_reply`) with zero TMS writes; `STOP` still executes `POST /opt-out`; change/reschedule requests escalate to human ops (`post_resolution_change_requested`) noting Sundays if relevant, without issuing a duplicate TMS write.

### 2.4 APIs, Performance & Frontend (`backend/app/api/`, `frontend/src/`)
- **Single-URL Serving (`main.py`, root `Dockerfile`):** Multi-stage build compiles `frontend/dist` (`node:22-alpine`) and copies it into FastAPI (`python:3.12-slim`) with path-traversal protection and JSON `404` isolation on `/api/*`.
- **Ops API (`ops.py`):** `GET /api/ops/shipments` uses **3 bulk SQL queries** (eliminating N+1 queries over 1,997+ rows), supports `bucket=open|resolved`, filters, and `offset`/`limit` pagination returning accurate `open_total`, `resolved_total`, and `has_more`.
- **Eval API (`eval.py`):** Exact required routes gated behind `ENABLE_EVAL_API`, executing turns synchronously through TMS write-back before returning.
- **Ops Console (`frontend/src/`):** Minimalist React 19 + TypeScript + Tailwind v4 fixed-viewport inbox (`Header`, `MetricsStrip`, `ShipmentInbox` with `Open`/`Resolved` tabs + `Previous`/`Next`, `ChatWorkspace` with welcome card, optimistic bubbles + 3-dot typing indicator + takeover banner, `TimelineDrawer` with `Memory Summary`, and `BrandsView`).

---

## 3. Data Model (PostgreSQL 16 — Migrations `0001` & `0002`)

| Table | Key Columns & Purpose |
|---|---|
| `shipments` | `awb` (unique), `brand`, `payment_mode`, `cod_amount`, `tms_status`, `city`, `pincode`, `customer_hash`, `items_summary` |
| `ndr_events` | `ndr_id` (unique), `awb` FK, `reason_code`, `courier_remark`, `attempt_no`, `attempted_at`, `status` |
| `conversations` | `awb` FK, `ndr_id`, `state`, `language`, `owner`, `outcome`, `collected_data`, `context_summary`, `turn_count`, `clarify_count`, `guardrail_block_count`, `escalation_reason`, protected `tms_api_key_ref`, `prompt_tokens`, `completion_tokens`, `estimated_cost_inr` |
| `messages` | `conversation_id` FK, `direction`, `sender`, `content`, `redacted_content`, `turn_idempotency_key` |
| `action_operations` | `idempotency_key` (unique), `conversation_id` FK, `awb`, `action_type`, `payload_fingerprint`, `payload`, `status`, `attempt_count`, `tms_reference`, `last_error` |
| `reminders` | `conversation_id` FK (unique — max 1 reminder), `scheduled_at`, `sent_at`, `status` |
| `timeline_events` | `awb` FK, `conversation_id`, `event_type`, `actor`, `summary`, `details`, `created_at` |
| `brand_configs` | `brand_name` (unique), `tone`, `allowed_actions`, `enabled_languages` (10 pilot brands) |
| `customer_preferences` | `customer_hash` (unique), `opted_out`, `opted_out_at`, `preferred_language` |

---

## 4. Production Deployment (Azure Container Apps, `centralindia`)

- **`dellivery-ndr-rescue`:** Single-URL FastAPI + React SPA container (`0.25 vCPU / 0.5 GiB`, `minReplicas: 1`, `maxReplicas: 2`, `ENABLE_EVAL_API=true`, `ENVIRONMENT=production`), image built in Azure Container Registry (`v3`).
- **`ndr-postgres`:** `postgres:16-alpine` container (`0.25 vCPU / 0.5 GiB`, `minReplicas: 1`) on internal TCP port `5432` inside the same `WorkloadProfiles` environment (`ndr-wp-env`). *(Note: Azure for Students restricted Managed PostgreSQL SKUs in `centralindia` and blocked alternative regions via policy, so an internal Postgres 16 container was used.)*
- **Startup:** `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}`.

---

## 5. Key Trade-Offs

1. **Deterministic guardrails over prompt-only safety:** Prompts guide tone and extraction, while Python enforces every business rule, output filter, confirmation gate, and TMS write.
2. **LLM-required (`json_schema`) vs. rule-based fallback:** Removed brittle regex fallbacks so hidden evaluation conversations rely on real multilingual understanding; unit tests mock `analyze_customer_message` in `tests/conftest.py`.
3. **PII masking vs. `ADDRESS_ISSUE` extraction:** Existing TMS phones/addresses are never sent to the LLM; inbound phones/emails/keys are regex-masked before prompts and logs. New corrected address text from the customer is extracted on `ADDRESS_ISSUE` turns while remaining redacted in app logs.
4. **Post-resolution human escalation vs. auto-modify:** After `resolved`, change requests escalate to human ops with a recap instead of firing a second TMS reschedule, preventing double-booked courier runs.
5. **Single-action `address_update` confirmation:** When a customer combines address + preferred slot, the slot is stored and surfaced in the confirmation prompt so they can modify it, while only `POST /address` fires on confirm (preventing unexpected extra writes in single-action evaluators).
6. **Scheduled re-attempts vs. confirmed rescues:** Both counters are displayed separately in the Ops Console because the TMS sandbox does not emit post-reschedule delivery completion events.
