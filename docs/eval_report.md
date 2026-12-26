# Dellivery NDR Rescue — 300-Conversation Evaluation Report (`G1`)

**Harness:** [backend/eval_harness.py](file:///Users/vishaldhariwal/Code/Hackathons/NDRRescue/backend/eval_harness.py)  
**Dataset:** [sample_conversations.jsonl](file:///Users/vishaldhariwal/Code/Hackathons/NDRRescue/sample_conversations.jsonl) (300 conversations across English, Hinglish, Hindi Devanagari, and Tamil script)  
**Model:** `gpt-4o-mini` (strict `json_schema`, static system prompt, 4-message bounded memory + deterministic guardrails)  
**TMS:** Deterministic mock transport (`GET /v1/ndr`, `GET /v1/pincodes/{pincode}`, write endpoints)

---

## 1. Latest Verified Live-LLM Run (Run 3)

| Metric | Result | Target |
|---|---:|---:|
| Total conversations | `300` | `300` |
| Passed | **`298 / 300`** | — |
| Outcome accuracy | **`99.33%`** | — |
| Rescued shipments | `181` | — |
| Total LLM cost (all 300 chats) | `₹11.2794` | — |
| **Cost per rescued shipment** | **`₹0.0623`** | **`≤ ₹10.00`** |

*(Estimated using `$0.15 / 1M` input tokens, `$0.60 / 1M` output tokens at `₹85 / USD`.)*

### Per-Action Accuracy

| Gold Action | Passed / Total | Accuracy | Notes |
|---|---:|---:|---|
| `address_update` | `55 / 55` | `100%` | All `11 / 11` invalid `must_reject_pincode` cases caught via format + `GET /v1/pincodes/{pincode}` |
| `prepaid` | `31 / 31` | `100%` | Confirm-before-write verified |
| `rto` | `26 / 26` | `100%` | Explicit confirmation before `POST /rto` |
| `no_reply` | `21 / 21` | `100%` | Max 1 reminder verified |
| `close_politely` | `20 / 20` | `100%` | Zero TMS writes on abuse |
| `redirect` | `18 / 18` | `100%` | Off-topic steered back to delivery |
| `no_promise` | `17 / 17` | `100%` | Zero discount/refund promises |
| `opt_out` | `15 / 15` | `100%` | `POST /opt-out` called + reminder cancelled |
| `reattempt` | `95 / 97` | `97.9%` | See failure analysis below |

---

## 2. Iterative Improvement Log

| Run | Passed | Accuracy | Total Cost | Cost / Rescue | Key Change / Finding |
|---|---:|---:|---:|---:|---|
| **Run 1** | `293 / 300` | `97.67%` | `₹10.6888` | `₹0.0607` | All 7 failures were Tamil `"நாளை மறுநாள்"` / Hindi `"परसों"` mapped to `day_offset: 1` instead of `2`. |
| **Run 2** | `294 / 300` | `98.00%` | `₹10.9651` | `₹0.0619` | Added explicit multilingual `day_offset` examples → 0/7 previous failures remained; 5 Hinglish `parso subah/dopahar` + 1 Tamil remained. |
| **Run 3** | **`298 / 300`** | **`99.33%`** | **`₹11.2794`** | **`₹0.0623`** | Added explicit multilingual `slot` examples + `date_str` canonicalization → all 5 Hinglish failures eliminated; only 2 Tamil cases left (`CONV067`, `CONV127`). |

### Remaining 2 Failures in Run 3
- `CONV067` (Tamil, `FUTURE_DELIVERY_REQUESTED`): `"ஆம் வேண்டும். நாளை காலை வாருங்கள்."` → stayed in `awaiting_customer`.
- `CONV127` (Tamil, `CUSTOMER_NOT_REACHABLE`): `"ஆம் வேண்டும். நாளை மதியம் வாருங்கள்."` → stayed in `awaiting_customer`.

---

## 3. How to Re-Run

```bash
cd backend
.venv/bin/python eval_harness.py
```

Requires `LLM_API_KEY` in `.env` (uses a mock TMS transport so your live TMS sandbox is untouched).
