# RepairConnect AI 2.0 — One-Page Platform Integration Design (No-Code Blueprint)

This single-page design explains how the RepairConnect AI multi-agent confirmation system plugs into an existing home-appliance booking platform safely and reliably.

```mermaid
flowchart LR
    BP["Existing Booking Platform"] -->|"POST /calls/simulate or Batch API"| API["FastAPI Integration Gateway"]
    TEL["Telephony Provider (Twilio / Exotel)"] -->|"HMAC-SHA256 Signed Webhook + Idempotency-Key"| API
    API --> LG["LangGraph 8-Agent Orchestrator"]
    LG -->|"Deterministic Rules + Locks"| PG[("PostgreSQL 16 (System of Record)")]
    LG -->|"Transcripts, Extracted JSON, Traces"| MG[("MongoDB 7 (AI Store)")]
    LG -->|"Hybrid BM25 + TF-IDF RRF"| RAG["Verified FAQ / Price / Safety KB"]
    PG -->|"Transactional Outbox Events"| REL["Outbox Relay Worker"]
    REL -->|"visit.confirmed / cancelled / escalated"| BP
    REL -->|"SMS / WhatsApp / Safety Pager"| NOTIF["Notification Service"]
    API -->|"Open Tickets"| HR["Human Review Dashboard"]
```

## 1. REST APIs
| Direction | Endpoint | Purpose |
| --- | --- | --- |
| Booking → AI | `POST /api/v1/calls/simulate` | Trigger confirmation turn for a scheduled `visit_id` (DND checked before dialing). |
| Booking → AI | `POST /api/v1/visits/{id}/reschedule` | Request safe slot move; preserves original slot if target is full. |
| Booking → AI | `POST /api/v1/visits/{id}/cancel` | Cancel visit, free slot, and auto-promote compatible waitlist entry. |
| Platform → Ops | `GET /api/v1/reviews` | Poll or stream escalated tickets (`burning_smell_safety`, `unknown_price`, `unclear_details`). |
| Ops → Platform | `GET /api/v1/audit/outbox` | Consume durable state-change events (`visit.confirmed`, `waitlist.promoted`, `customer.dnd_enabled`). |

## 2. Webhooks & Security
- **Inbound Telephony Webhook:** `POST /api/v1/webhooks/telephony`
  - Verified with **HMAC-SHA256** (`X-Signature-256`) using constant-time `hmac.compare_digest`.
  - Protected against provider retries with **`Idempotency-Key`** stored in PostgreSQL `idempotency_keys`.
- **Auth & Abuse Control:** JWT Bearer tokens (`HS256`), `bcrypt` password hashes, role checks, per-IP sliding-window rate limiting, and security headers (`nosniff`, `DENY`).

## 3. Database Tables & Responsibilities
- **PostgreSQL (Relational, ACID, Strong Constraints):** `customers` (with `dnd_enabled`), `technicians` (skills, zones), `visits` (with partial unique index `uq_active_technician_slot` mathematically blocking double-booking), `waiting_list`, `call_responses`, `final_schedule` (unique `(technician_id, scheduled_date, slot_start)`), `human_review_queue`, `outbox_events`, `idempotency_keys`, `audit_logs`, `users`.
- **MongoDB (Flexible AI Documents):** `call_transcripts` (full conversation + extracted JSON + `routed_to_human`), `agent_decision_logs` (step-level reasoning & latency), `evaluation_runs`, `rag_documents`.

## 4. Failure Handling & Guarantees
1. **No Answer / Wrong Key:** Always persisted to `call_responses`; wrong key retries once with IVR prompt, then escalates; `no_answer` creates a low-severity callback ticket.
2. **LLM Timeout / Missing API Keys:** Graceful fallback to deterministic offline bilingual parser (`effective_llm_mode: offline`); zero hallucinated prices or safety advice.
3. **Concurrent Slot Conflict:** Row-level lock (`SELECT ... FOR UPDATE`) + PostgreSQL partial unique index rolls back the losing transaction cleanly; original visit is always preserved when a requested alternative slot is full.
4. **Database / Webhook Outage:** Transactional outbox ensures events are written atomically with state changes and retried until acknowledged without losing confirmations or emergency alerts.
5. **Emergency Safety Hazards:** Burning smell / smoke / sparks bypass scheduling completely, create a `CRITICAL` human ticket, and return verified MCB/switch-off safety guidance immediately.
6. **Legal Opt-Out (DND):** "Do not call me again" persists `dnd_enabled = true` and blocks all future outbound calls at the Calling Agent gate before dialing.
