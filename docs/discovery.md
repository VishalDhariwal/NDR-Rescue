# Dellivery NDR Rescue — Discovery & Scoping Note

**Author:** Forward Deployed Engineer (5-Day Pilot)  
**Client:** Dellivery (Last-Mile Operations, ~2,000 D2C Brands)  
**Date:** December 22, 2026  

---

## 1. Users & Stakeholders

- **End Customers (COD Shoppers):** Receive WhatsApp-style chat outreach after a failed delivery; reply in English, Hindi (Devanagari), Hinglish (Roman), or Tamil (Tamil script).
- **NDR Desk Agents (40-person Gurugram team):** Monitor live conversations, handle escalated edge cases (`needs_human`), and take over/hand back any chat.
- **Head of Last-Mile Operations (Ritu Malhotra):** Tracks pilot KPIs (contacted, resolved, rescued %, time to resolve, cost per rescued shipment) and brand-level RTO reduction.
- **D2C Brands (10 pilot brands, 2,000 total):** Care about lowering RTO freight losses without unauthorized discounts, refunds, or spam.

## 2. Today's Process & Baseline

1. ~18% of COD orders fail on the first delivery attempt (`CUSTOMER_NOT_REACHABLE`, `ADDRESS_ISSUE`, `FUTURE_DELIVERY_REQUESTED`, `CUSTOMER_REFUSED`, `COD_NOT_READY`).
2. Failed events land in the legacy TMS. Ops agents export/read spreadsheets and manually call customers.
3. **Baseline performance:** ~35% customer reach rate, often after the courier has already marked the shipment for Return to Origin (RTO).
4. **Unit economics:** Each preventable RTO costs the brand **₹150–₹200** in two-way freight, driving brand churn.

## 3. Target Workflow & Success Metrics

**Target flow:** Poll paginated NDRs from TMS (with optional webhook acceleration) → initiate multilingual chat within **30 minutes** → classify intent & collect structured details → validate rules/pincode → confirm explicitly with customer → execute idempotent TMS write-back → log full timeline & surface in Ops Console.

| Metric | Baseline | 4-Week Pilot Target | Definition |
|---|---:|---:|---|
| Reach SLA | Manual / late | **< 30 min** | Time from NDR `attempted_at` to first outbound chat message |
| Pilot RTO Rate | **31%** | **< 24%** | Confirmed RTOs / total pilot NDRs |
| Re-attempt Success | ~35% reach | **> 70%** | Delivered re-attempts / scheduled re-attempts |
| Median Time to Resolve | Hours–days | **< 2 hours** | NDR detection to verified TMS resolution |
| AI + Infra Cost | Manual desk | **≤ ₹10 / rescue** | Total LLM token + infra cost / rescued shipments |

> **Metric integrity:** The Ops Console separates **scheduled re-attempts** (TMS write verified) from **confirmed rescues/deliveries** (courier delivery outcome) so recovery numbers are never inflated.

## 4. Scope & Non-Scope

### In Scope (Pilot)
- **M1–M6 Mandatory:** Paginated TMS polling (`50/page`, `30 req/min/key`), retries/backoff, `Idempotency-Key` + reconciliation; multilingual agent (`en`, `hi`, `hinglish`, `ta`) covering all 5 `reason_code`s and 9 gold outcomes; pincode format + `GET /v1/pincodes/{pincode}` validation; explicit confirmation before TMS writes; max 1 reminder; immediate `STOP` opt-out (`POST /opt-out`); PII masking; Ops Console with filters, transcript, timeline, human takeover, and metrics; exact `/api/eval/*` hooks.
- **Good-to-have (after P0):** 300-conversation eval harness with ₹ cost/rescue (`G1`); per-brand config seeded for the 10 pilot brands (`G2`).

### Explicitly Out of Scope (Non-Scope)
- Promising refunds, discounts, free delivery, or custom payment links (brand-billing liability).
- Scheduling re-attempts outside **today to +3 days (IST)**, on **Sundays**, or outside `morning | afternoon | evening`.
- Multi-agent swarms or vector/RAG databases (structured TMS + brand config suffice).
- Outbound voice calling (`P2` bonus — deferred until all P0/P1 requirements pass).

## 5. Key Risks & Mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| **TMS drops write response after committing** | Double-booked re-attempts, courier penalties | Persist deterministic `idempotency_key` before sending; pass `Idempotency-Key` header; reconcile via `GET /v1/shipments/{awb}` before any retry. |
| **TMS 5xx, 429 (30 rpm/key), dropped webhooks** | Missed NDRs or failed write-backs | Poll paginated `GET /v1/ndr` as primary path; centralized per-key rate limiter; bounded exponential backoff + `Retry-After`. |
| **PII leakage vs. `ADDRESS_ISSUE` extraction** | Legal/compliance violation | Strip `customer.phone` and existing TMS address from prompts; regex-redact phones/emails from inbound text before LLM calls; redact all PII, raw messages, and keys in app logs; disable LLM provider retention where supported. |
| **Unauthorized discounts / hallucinated slots** | Brand disputes & failed runs | Strict `no_promise` guardrail; deterministic backend validation of IST dates, Sundays, slots, and pincode serviceability before writes. |
| **Spamming or fighting angry/non-replying users** | Customer complaints & opt-out violations | Max 1 persisted reminder; polite close on abuse; immediate `STOP` suppression + `POST /opt-out`; backend-enforced human takeover lock. |
