# REST & WebSocket API Reference (`/api/v1`)

Interactive OpenAPI/Swagger documentation is served live at `http://localhost:8000/docs`.

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/api/v1/health` | Liveness probe. |
| `GET` | `/api/v1/ready` | Readiness & diagnostics (PostgreSQL, MongoDB, RAG, LLM mode, LangSmith, required demo queries). |
| `POST` | `/api/v1/auth/login` | Authenticate user, return HS256 JWT. |
| `POST` | `/api/v1/auth/register` | Register operator/viewer user. |
| `GET` | `/api/v1/auth/me` | Current authenticated user (requires Bearer JWT). |
| `GET` | `/api/v1/dashboard/overview` | Live KPIs, chart datasets, and recent MongoDB transcripts. |
| `GET` | `/api/v1/calls/ivr-prompt` | Exact IVR menu prompt (EN/HI) and DTMF options. |
| `GET` | `/api/v1/calls/topology` | Exported 8-node LangGraph graph definition. |
| `POST` | `/api/v1/calls/simulate` | Execute the 8-agent LangGraph workflow (supports `dry_run`). |
| `GET` | `/api/v1/calls/transcripts` | Query MongoDB `call_transcripts` (filter `routed_to_human`). |
| `WS` | `/api/v1/calls/ws` | Real-time WebSocket stream of processed call events. |
| `GET` | `/api/v1/visits` | List visits with status/date filters. |
| `GET` | `/api/v1/visits/calendar` | Technician × 2-hour slot schedule matrix. |
| `POST` | `/api/v1/visits` | Atomic visit booking (returns `409` on slot conflict). |
| `POST` | `/api/v1/visits/{id}/confirm` | Confirm visit & sync `final_schedule`. |
| `POST` | `/api/v1/visits/{id}/reschedule` | Safe reschedule (preserves original slot when target is full). |
| `POST` | `/api/v1/visits/{id}/cancel` | Cancel visit, free slot, and auto-promote waitlist. |
| `GET/POST` | `/api/v1/technicians` | List/create technicians with skills, zones, and utilization. |
| `GET/POST` | `/api/v1/customers` | List/create customers (filter `dnd_only`). |
| `PATCH` | `/api/v1/customers/{id}/dnd` | Toggle customer DND opt-out flag with audit logging. |
| `GET/POST` | `/api/v1/waitlist` | Manage waiting list entries. |
| `POST` | `/api/v1/waitlist/auto-promote` | Trigger deterministic waitlist promotion for an open slot. |
| `GET/PATCH` | `/api/v1/reviews` | Inspect/claim/resolve human escalation queue tickets. |
| `GET/POST/DELETE` | `/api/v1/knowledge/documents` | Manage Hybrid RAG corpus documents. |
| `POST` | `/api/v1/knowledge/search` | Hybrid BM25 + TF-IDF RRF search with citations & confidence. |
| `POST` | `/api/v1/evaluation/run` | Run all 8 mandatory Shramii scenarios + JSONL + RAG benchmarks. |
| `GET` | `/api/v1/evaluation/history` | List persisted MongoDB evaluation runs. |
| `GET` | `/api/v1/evaluation/jsonl` | Validate & view fine-tuning JSONL samples. |
| `GET` | `/api/v1/evaluation/traces` | Inspect LangSmith status & local execution traces. |
| `GET` | `/api/v1/audit/logs` | Immutable PostgreSQL audit trail. |
| `GET` | `/api/v1/audit/outbox` | Transactional outbox event feed. |
| `GET` | `/api/v1/audit/mongo-human-cases` | Live MongoDB query finding cases routed to a human. |
| `POST` | `/api/v1/webhooks/telephony` | HMAC-SHA256 signed + `Idempotency-Key` protected webhook. |
