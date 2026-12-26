# Dellivery NDR Rescue

AI-powered Non-Delivery Report (NDR) Rescue system for Dellivery COD shipments. Contacts customers in **English, Hindi (Devanagari), Hinglish, and Tamil (Tamil script)**, validates delivery slots and pincodes, confirms outcomes, executes idempotent TMS write-backs, and gives operations teams live visibility and human takeover.

---

## Feature Status

- **M1 Discovery (`docs/discovery.md`):** Implemented ([docs/discovery.md](docs/discovery.md))
- **M2 TMS Integration:** Implemented — Bearer auth, pagination, per-key 30 req/min rate limit, exponential backoff + `Retry-After`, `Idempotency-Key`, and `GET /v1/shipments/{awb}` lost-response reconciliation
- **M3 Conversation Agent:** Implemented — strict `json_schema` LLM extraction (`LLM_API_KEY` required), 4-message sliding window + 300-char rolling `context_summary`, all 5 `reason_code` workflows, 9 gold outcomes, IST today–+3 / no-Sunday / discrete slot rules, pincode format + serviceability check, multi-intent `address_update` + preferred slot, confirmation gate, max 1 reminder, `STOP` opt-out, abuse closing, `no_promise`, HITL escalation, and post-resolution recap / change-request escalation
- **M4 Write-back & Timeline:** Implemented — verified TMS writes + full per-AWB `timeline_events`
- **M5 Ops Console:** Implemented — minimalist two-pane inbox with KPI metrics, filters, WhatsApp-style chat view with typing indicator, timeline & memory drawer, TMS operation history, and human takeover/handback
- **M6 Safety:** Implemented — PII masking in prompts/logs, deterministic output guardrails (`backend/app/agent/guardrails.py`), no discount/refund promises, `STOP` → `POST /opt-out` + cross-shipment suppression
- **G1 300-Conversation Eval Harness:** Implemented (`backend/eval_harness.py`) — **`294/300` (`98.0%`)** live `gpt-4o-mini` at **`₹0.0619` per rescued shipment**
- **G2 Per-Brand Config:** Implemented — seeded for all 10 pilot brands
- **Eval Hooks:** Implemented behind `ENABLE_EVAL_API=true` (`POST /api/eval/conversations`, `POST /api/eval/conversations/{id}/messages`)

---

## Prerequisites & Local Setup

- Python 3.11+ (`uv` recommended)
- Node.js 20+ and npm
- PostgreSQL 16 (local, Docker, or free Supabase Postgres)

### 1. Environment Variables

Copy `.env.example` to `.env` and fill in your values:

```bash
cp .env.example .env
```

Key variables:
- `DATABASE_URL`: PostgreSQL URL (`postgres://` / `postgresql://` URLs from Supabase/Render are automatically normalized to `postgresql+psycopg://`)
- `TMS_BASE_URL`: `https://d2fx6o52qv8n2b.cloudfront.net`
- `TMS_API_KEY`: Sandbox tenant key from `POST /v1/sandbox/tenants`
- `LLM_API_KEY` / `LLM_MODEL`: Required OpenAI-compatible key and model (e.g., `gpt-4o-mini`)
- `ENABLE_EVAL_API`: Set `true` on evaluation deployments
- `CORS_ORIGINS`: Comma-separated allowed frontend origins

### 2. Backend

```bash
cd backend
uv venv .venv
uv pip install --python .venv/bin/python -e ".[dev]"
.venv/bin/alembic upgrade head
.venv/bin/uvicorn app.main:app --reload --port 8000
```

### 3. Frontend (Dev Mode)

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. No login is required for the pilot Ops Console demo.

---

## Single-URL Docker & Cloud Deployment (Supabase + Render / Railway)

The root [Dockerfile](Dockerfile) builds `frontend/dist` and serves it directly from FastAPI at `/` alongside `/api/eval/*`, `/api/ops/*`, and `/health` on a **single live URL**:

```bash
# Test the exact production single-URL container locally
docker compose up --build
```

For cloud deployment (e.g., **Supabase** free Postgres + **Render** via [render.yaml](render.yaml)):
1. Create a free Supabase project and copy the **Session Pooler** Postgres URL (for IPv4 compatibility, keeping `?sslmode=require`).
2. Deploy the Docker web service (`Dockerfile`) with:
   - `DATABASE_URL=<supabase_session_pooler_url>`
   - `ENABLE_EVAL_API=true`
   - `TMS_API_KEY=<sandbox_key>`
   - `LLM_API_KEY=<openai_key>`
   - `LLM_MODEL=gpt-4o-mini`
   - `CORS_ORIGINS=<your_live_https_url>`

---

## Verification & Test Log

- **Backend unit & integration tests:** `cd backend && .venv/bin/pytest -v` → **30 passed**
- **Live-LLM 300-conversation eval (`gpt-4o-mini`):** `cd backend && .venv/bin/python eval_harness.py` → **`294/300` (`98.0%`)**, total cost `₹10.9651`, **`₹0.0619` per rescued shipment** (budget `≤ ₹10/rescue`):
  - `address_update`: `55/55` (all 11 `must_reject_pincode` cases caught)
  - `prepaid`: `31/31` | `rto`: `26/26` | `no_reply`: `21/21`
  - `close_politely`: `20/20` | `redirect`: `18/18` | `no_promise`: `17/17` | `opt_out`: `15/15`
  - `reattempt`: `91/97`
- **Backend lint:** `cd backend && .venv/bin/ruff check app tests eval_harness.py` → **All checks passed**
- **Frontend build:** `cd frontend && npm run build` → **`tsc -b && vite build` passed**

---

## AI Usage Log

- **Design & Implementation:** Used AI coding assistance to review the brief against the pilot dataset, inspect the live TMS sandbox API, scaffold FastAPI/React/Alembic, implement the TMS client, orchestrator, deterministic guardrails, 3-layer bounded memory, HITL escalation, post-resolution handling, and minimalist UI.
- **Runtime AI:** `backend/app/agent/nlu.py` uses `gpt-4o-mini` with strict `json_schema` structured outputs, PII masking, a static cached system prompt, and a 4-message sliding window; all state transitions, guardrails, validations, and TMS writes are deterministic Python code.
