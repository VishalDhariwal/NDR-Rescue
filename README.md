# Dellivery NDR Rescue

AI-powered Non-Delivery Report (NDR) Rescue platform for Dellivery cash-on-delivery (COD) shipments. Reaches customers in **English, Hindi (Devanagari), Hinglish (Roman), and Tamil (Tamil script)** through a WhatsApp-style chat interface, validates delivery dates/slots and pincodes, confirms outcomes before acting, performs idempotent TMS write-backs with lost-response reconciliation, and provides a live Operations Console with human takeover.

**Live Deployment (UI + Eval API):** `https://dellivery-ndr-rescue.wittygrass-f82a59aa.centralindia.azurecontainerapps.io`  
*(Azure Container Apps `centralindia`, `minReplicas: 1`, PostgreSQL 16, `ENABLE_EVAL_API=true`, no login required for the demo Ops Console.)*

---

## Feature Status

| Requirement | Status | Implementation |
|---|---|---|
| **M1 — Discovery Note** | Complete | [docs/discovery.md](docs/discovery.md) (≤ 2 pages: users, baseline process, RTO/re-attempt metrics, scope/non-scope, risks) |
| **M2 — TMS Integration** | Complete | [backend/app/tms/](backend/app/tms/) (`Bearer` auth, 50/page pagination, centralized **30 req/min per API key** limiter, retries with exponential backoff + `Retry-After`, fail-fast on `400/401/403/404/422`, `Idempotency-Key` + `GET /v1/shipments/{awb}` reconciliation) |
| **M3 — Conversation Agent** | Complete | [backend/app/agent/](backend/app/agent/) & [conversation_orchestrator.py](backend/app/services/conversation_orchestrator.py) — all 5 `reason_code` workflows, 9 gold outcomes, strict `json_schema` (`gpt-4o-mini`), 4-message bounded memory + rolling `context_summary`, IST today–+3 / no-Sunday / `morning\|afternoon\|evening` rules, canonical `date_str`, confirm-before-write, max 1 reminder, polite close on refusal/abuse |
| **M4 — Write-back & Timeline** | Complete | [tms_write_service.py](backend/app/services/tms_write_service.py) — verified TMS writes (`reattempt`, `address`, `payment-mode`, `rto`, `opt-out`) + chronological per-AWB `timeline_events` |
| **M5 — Ops Console** | Complete | [frontend/src/](frontend/src/) — minimalist two-pane inbox with **Open / Resolved** tabs, **Previous / Next** pagination (3 bulk SQL queries, zero N+1), search & filters, WhatsApp-style chat with typing indicator, collapsible **Timeline & Memory** drawer, human takeover/handback, and KPIs (`Contacted`, `Resolved`, `Rescued %`, `Median Resolve`, `Cost / rescue`) |
| **M6 — Safety** | Complete | [pii.py](backend/app/agent/pii.py) & [guardrails.py](backend/app/agent/guardrails.py) — PII masking in prompts/logs, `<customer_message>` fencing, deterministic output guardrails (blocks discounts/refunds/freebies, secrets, fake URLs/phones, invented hourly ETAs, premature claims), immediate `STOP` → `POST /opt-out` + cross-shipment suppression |
| **G1 — 300-Case Eval Harness** | Complete | [backend/eval_harness.py](backend/eval_harness.py) & [docs/eval_report.md](docs/eval_report.md) — **`298/300` (`99.33%`)** live `gpt-4o-mini` at **`₹0.0623` / rescued shipment** |
| **G2 — Per-Brand Config** | Partial | Seeded for all 10 pilot brands and editable via `GET/PATCH /api/ops/brands` + **Brands** tab; runtime enforcement inside the orchestrator is a Week-1 follow-up |
| **Bonus — Pincode Serviceability** | Complete (Live) | 6-digit validation + live `GET /v1/pincodes/{pincode}` (`55/55` on `address_update`, catching all `11/11` `must_reject_pincode` cases) |
| **Bonus — Hindi & Tamil Script** | Complete (Live) | Devanagari (Hindi) and Tamil script replies across templates and LLM output |
| **Bonus — Outbound Voice Call** | Out of Scope | Intentionally deferred (`P2`) to prioritize reliability, guardrails, and core requirements |

### Known Limitations (Honest Pilot Scope)
- **Background loops:** `POST /api/ops/poll-ndr` (**Sync TMS**) and `process_due_reminders()` (`reminder_worker.py`) are implemented and tested, but run on-demand rather than on an in-container cron loop.
- **Confirmed deliveries:** The TMS sandbox stops at `REATTEMPT_SCHEDULED` / `ADDRESS_UPDATED` / `PREPAID` / `RTO` (no courier delivery callback), so the dashboard explicitly separates **scheduled re-attempts** from **confirmed deliveries**.
- **Runtime brand enforcement:** `brand_configs` are persisted and editable in the UI, but not yet enforced per turn in `conversation_orchestrator.py`.

---

## Automated Evaluation API Contract (`ENABLE_EVAL_API=true`)

Both required routes are enabled on the live deployment at the same base URL:

1. **`POST /api/eval/conversations`**
   - Request: `{"awb": "<shipment AWB>", "tms_api_key": "<TMS sandbox key>"}`
   - Response: `{"conversation_id": "<id>", "messages": [{"text": "<agent message>"}]}`
2. **`POST /api/eval/conversations/{id}/messages`**
   - Request: `{"text": "<customer message>"}`
   - Response: `{"messages": [{"text": "<agent reply>"}]}` (blocks synchronously until agent handling and any TMS write-back + reconciliation complete)

---

## Prerequisites & Local Setup

- **Python** 3.11+ (`uv` recommended)
- **Node.js** 20+ and npm
- **PostgreSQL** 16 (local, Docker, or hosted)

### 1. Environment Variables

Copy [.env.example](.env.example) to `.env` and fill in your credentials (never commit `.env`):

| Variable | Purpose | Example / Default |
|---|---|---|
| `DATABASE_URL` | PostgreSQL connection URL (`postgres://` / `postgresql://` auto-normalized to `postgresql+psycopg://`) | `postgresql+psycopg://postgres:postgres@localhost:5432/ndr_rescue` |
| `TMS_BASE_URL` | Dellivery TMS base URL | `https://d2fx6o52qv8n2b.cloudfront.net` |
| `TMS_API_KEY` | Sandbox tenant key from `POST /v1/sandbox/tenants` | *(required for Sync TMS / Ops chat)* |
| `TMS_RATE_LIMIT_PER_MIN` | Per-key rate limit cap | `30` |
| `LLM_API_KEY` | OpenAI-compatible API key (**required**) | *(your key)* |
| `LLM_MODEL` | Structured-output model | `gpt-4o-mini` |
| `ENABLE_EVAL_API` | Mount `/api/eval/*` routes | `false` (set `true` for evaluation) |
| `CORS_ORIGINS` | Allowed browser origins | `http://localhost:5173` |
| `SECRET_KEY` | Application secret key | *(random hex in production)* |

### 2. Run Backend & Database Migrations

```bash
cd backend
uv venv .venv
uv pip install --python .venv/bin/python -e ".[dev]"
.venv/bin/alembic upgrade head
.venv/bin/uvicorn app.main:app --reload --port 8000
```

### 3. Run Frontend (Dev Mode)

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` (no login required).

### 4. Single-URL Docker Container

The root [Dockerfile](Dockerfile) builds `frontend/dist` and serves it directly from FastAPI at `/` alongside `/api/eval/*`, `/api/ops/*`, and `/health`:

```bash
docker compose up --build
```

---

## Verification & Test Log

| Check | Command | Result |
|---|---|---|
| **Backend unit & integration tests** | `cd backend && .venv/bin/pytest -v` | **`30 passed in 0.67s`** |
| **Live-LLM 300-case eval (`G1`)** | `cd backend && .venv/bin/python eval_harness.py` | **`298/300` (`99.33%`)**, total `₹11.2794`, **`₹0.0623` / rescue** ([docs/eval_report.md](docs/eval_report.md)) |
| **Backend lint** | `cd backend && .venv/bin/ruff check app tests eval_harness.py` | **`All checks passed!`** |
| **Frontend build** | `cd frontend && npm run build` | **`tsc -b && vite build` passed (`750ms`)** |
| **Live Azure smoke test** | `GET /health`, `GET /`, `GET /api/ops/shipments`, `POST /api/eval/*` | **All `200 OK`** (`1,997` synced NDRs; end-to-end `reattempt` write-back verified) |

### Eval Category Breakdown (`gpt-4o-mini`)
- `address_update`: **`55/55`** (all `11/11` invalid `must_reject_pincode` cases caught)
- `prepaid`: **`31/31`** | `rto`: **`26/26`** | `no_reply`: **`21/21`**
- `close_politely`: **`20/20`** | `redirect`: **`18/18`** | `no_promise`: **`17/17`** | `opt_out`: **`15/15`**
- `reattempt`: **`95/97`** *(only 2 Tamil cases remaining; see [docs/eval_report.md](docs/eval_report.md))*

---

## Documentation Index
- [docs/discovery.md](docs/discovery.md) — Discovery note & scoping (`M1`, ≤ 2 pages)
- [ARCHITECTURE.md](ARCHITECTURE.md) — System design, data model, reliability, guardrails, and trade-offs
- [docs/eval_report.md](docs/eval_report.md) — Detailed 300-conversation evaluation report (`G1`)

---

## AI Usage Log
- **Design & Implementation:** AI coding assistance was used to analyze the brief and pilot datasets, inspect the live TMS sandbox API, scaffold FastAPI/React/Alembic, build the TMS client/orchestrator/guardrails/eval harness, refine the minimalist Ops Console, fix live-discovered bugs (N+1 listing query, `day_offset` overwriting `date_str`, premature HITL escalation on clear questions, `LocalProtocolError` from duplicate env line), and deploy to Azure Container Apps.
- **Runtime AI:** [backend/app/agent/nlu.py](backend/app/agent/nlu.py) uses `gpt-4o-mini` strictly for multilingual NLU/extraction under `json_schema` with PII masking, static prompt caching, and a 4-message sliding window. All guardrails, validations, state transitions, HITL rules, and TMS writes execute deterministically in Python.
