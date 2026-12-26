# Dellivery NDR Rescue — 300-Conversation Evaluation Report (`G1`)

**Harness:** [backend/eval_harness.py](file:///Users/vishaldhariwal/Code/Hackathons/NDRRescue/backend/eval_harness.py)  
**Dataset:** [sample_conversations.jsonl](file:///Users/vishaldhariwal/Code/Hackathons/NDRRescue/sample_conversations.jsonl) (300 conversations across English, Hinglish, Hindi Devanagari, and Tamil script)  
**Model:** `gpt-4o-mini` (strict `json_schema`, static system prompt, 4-message bounded memory + deterministic guardrails)  
**TMS:** Deterministic mock transport (`GET /v1/ndr`, `GET /v1/pincodes/{pincode}`, write endpoints)

---

## 1. Latest Verified Live-LLM Run

| Metric | Result | Target |
|---|---:|---:|
| Total conversations | `300` | `300` |
| Passed | **`294 / 300`** | — |
| Outcome accuracy | **`98.0%`** | — |
| Rescued shipments | `177` | — |
| Total LLM cost (all 300 chats) | `₹10.9651` | — |
| **Cost per rescued shipment** | **`₹0.0619`** | **`≤ ₹10.00`** |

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
| `reattempt` | `91 / 97` | `93.8%` | See failure analysis below |

---

## 2. Iterative Improvement Log

1. **Run 1 (`293 / 300`, `97.67%`, `₹0.0607` / rescue):**
   - All 7 failures were the same off-by-one mistake: `gpt-4o-mini` mapped `"நாளை மறுநாள்"` (Tamil) and `"परसों"` (Hindi) — both meaning day after tomorrow (`day_offset: 2`) — to `day_offset: 1`.
   - **Fix:** Added explicit multilingual `day_offset` examples (`0=today/aaj/आज/இன்று, 1=tomorrow/kal/कल/நாளை, 2=parso/परसों/நாளை மறுநாள்`) to `_STATIC_SYSTEM_PROMPT` in `backend/app/agent/nlu.py`.
2. **Run 2 (`294 / 300`, `98.0%`, `₹0.0619` / rescue):**
   - Eliminated all 7 previous Tamil/Hindi `day_offset` failures.
   - **Remaining 6 failures:**
     - `CONV002`, `CONV069`, `CONV110`, `CONV138`, `CONV247` (Hinglish: `"parso subah"` / `"parso dopahar"`): stalled in `collecting_details` (missing slot extraction or date/slot pairing).
     - `CONV158` (Tamil: `"ஆம் வேண்டும். நாளை காலை வாருங்கள்."`): remained in `awaiting_customer`.
   - **Subsequent fixes applied (after Run 2):** Added explicit multilingual `slot` examples (`subah`/`dopahar`/`dophr`/`shaam`/`सुबह`/`दोपहर`/`शाम`/`காலை`/`மதியம்`/`மாலை`) to `nlu.py`, prioritized `date_str` over stale `day_offset` on slot-only turns, and added `test_slot_only_reply_does_not_overwrite_chosen_date` (all **30** pytest tests passing).

---

## 3. How to Re-Run

```bash
cd backend
.venv/bin/python eval_harness.py
```

Requires `LLM_API_KEY` in `.env` (uses a mock TMS transport so your live TMS sandbox is untouched).
