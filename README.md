# Dellivery NDR Rescue

AI-powered Non-Delivery Report (NDR) Rescue system for Dellivery COD shipments. Contacts customers in **English, Hindi (Devanagari), Hinglish, and Tamil (Tamil script)**, validates delivery slots and pincodes, confirms outcomes, executes idempotent TMS write-backs, and gives operations teams live visibility and human takeover.

---

## Feature Status

- **M1 Discovery (`docs/discovery.md`):** Implemented ([docs/discovery.md](docs/discovery.md))
- **M2 TMS Integration:** Implemented — Bearer auth, pagination, per-key 30 req/min rate limit, exponential backoff + `Retry-After`, `Idempotency-Key`, and `GET /v1/shipments/{awb}` lost-response reconciliation
- **M3 Conversation Agent:** Implemented — all 5 `reason_code` workflows, 9 gold outcomes, IST today–+3 / no-Sunday / discrete slot rules, pincode format + serviceability check, confirmation gate, max 1 reminder, `STOP` opt-out, abuse closing, `no_promise`
- **M4 Write-back & Timeline:** Implemented — verified TMS writes + full per-AWB `timeline_events`
- **M5 Ops Console:** Implemented — KPI metrics, filters, WhatsApp-style chat view, timeline, TMS operation history, human takeover/handback
- **M6 Safety:** Implemented — PII masking in prompts/logs, no discount/refund promises, `STOP` → `POST /opt-out` + cross-shipment suppression
- **G1 300-Conversation Eval Harness:** Implemented (`backend/eval_harness.py`) — **300/300 (100.0%)**
- **G2 Per-Brand Config:** Implemented — seeded for all 10 pilot brands
- **Eval Hooks:** Implemented behind `ENABLE_EVAL_API=true` (`POST /api/eval/conversations`, `POST /api/eval/conversations/{id}/messages`)

---

## Prerequisites & Local Setup

- Python 3.11+ (`uv` recommended)
- Node.js 20+ and npm
- PostgreSQL 16 (or Docker via `docker compose up -d`)

### 1. Environment Variables

Copy `.env.example` to `.env` and fill in your values:

```bash
cp .env.example .env
```

Key variables:
- `DATABASE_URL`: PostgreSQL connection string (`postgresql+psycopg://postgres:postgres@localhost:5432/ndr_rescue`)
- `TMS_BASE_URL`: `https://d2fx6o52qv8n2b.cloudfront.net`
- `TMS_API_KEY`: Sandbox tenant key from `POST /v1/sandbox/tenants`
- `LLM_API_KEY` / `LLM_MODEL`: Optional OpenAI-compatible key (falls back to deterministic multilingual NLU if unset)
- `ENABLE_EVAL_API`: Set `true` only on evaluation deployments
- `CORS_ORIGINS`: Comma-separated allowed frontend origins

### 2. Backend

```bash
cd backend
uv venv .venv
uv pip install --python .venv/bin/python -e ".[dev]"
.venv/bin/alembic upgrade head
.venv/bin/uvicorn app.main:app --reload --port 8000
```

### 3. Frontend

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. No login is required for the pilot Ops Console demo.

---

## Verification & Test Log

- **Backend unit & integration tests:** `cd backend && .venv/bin/pytest -v` → **16 passed**
- **300-conversation eval harness:** `cd backend && .venv/bin/python eval_harness.py` → **300/300 (100.0%)** across all 9 gold actions (`address_update` 55/55, `reattempt` 97/97, `prepaid` 31/31, `rto` 26/26, `no_reply` 21/21, `close_politely` 20/20, `redirect` 18/18, `no_promise` 17/17, `opt_out` 15/15)
- **Backend lint:** `cd backend && .venv/bin/ruff check app tests eval_harness.py` → **All checks passed**
- **Frontend build:** `cd frontend && npm run build` → **`tsc -b && vite build` passed**

---

## AI Usage Log

- **Design & Implementation:** Used AI coding assistance to review the brief against the pilot dataset, inspect the live TMS sandbox API, scaffold FastAPI/React/Alembic, implement the TMS client/orchestrator/eval harness, and iteratively fix NLU edge cases revealed by the 300-conversation evaluation.
- **Runtime AI:** `backend/app/agent/nlu.py` uses an OpenAI-compatible structured JSON model (with PII masking and a deterministic multilingual fallback) strictly for NLU extraction; all state transitions, validations, and TMS writes are deterministic backend code.
