# System Architecture — RepairConnect AI 2.0

## High-Level Architecture

```mermaid
flowchart TB
    UI["React 18 + TypeScript + Tailwind Dashboard (:5173 / nginx:80)"]
    UI -->|"REST + WebSocket"| API["FastAPI Backend (:8000)"]
    API --> SEC["JWT Auth · HMAC Webhook Verify · Rate Limit · Correlation IDs"]
    SEC --> LG["LangGraph StateGraph (8 Specialized Agents)"]
    LG --> LLM["LangChain Structured Output (OpenAI/Groq or Offline Adapter)"]
    LG --> RAG["Hybrid RAG (BM25 + TF-IDF Word/Char Cosine + RRF)"]
    LG --> SCHED["Deterministic Scheduling Engine (SELECT FOR UPDATE)"]
    SCHED --> PG[("PostgreSQL 16")]
    LG --> MG[("MongoDB 7")]
    LG --> LS["LangSmith Cloud / Local Trace Buffer"]
```

## Database ER Diagram (PostgreSQL)

```mermaid
erDiagram
    CUSTOMERS ||--o{ VISITS : books
    CUSTOMERS ||--o{ WAITING_LIST : requests
    TECHNICIANS ||--o{ VISITS : assigned
    VISITS ||--o{ CALL_RESPONSES : logs
    VISITS ||--o| FINAL_SCHEDULE : publishes
    VISITS ||--o{ HUMAN_REVIEW_QUEUE : escalates
    TECHNICIANS ||--o{ FINAL_SCHEDULE : works
```

## Why PostgreSQL vs. MongoDB?

| Data Type | Database | Engineering Reason |
| --- | --- | --- |
| Customers, DND flags, visits, technicians, waiting list, final schedule | **PostgreSQL** | Strong ACID transactions, foreign keys, row-level locking (`SELECT ... FOR UPDATE`), and the partial unique index `uq_active_technician_slot` that mathematically prevents double-booking even under concurrent requests. |
| Call responses, human review queue, outbox events, idempotency keys, audit logs | **PostgreSQL** | Auditability, transactional outbox atomicity (business mutation + event committed together), and reliable SQL reporting (`JOIN` across technicians and schedule). |
| Call transcripts, extracted JSON, agent decision logs, RAG custom docs, eval runs | **MongoDB** | Nested, variable-length, rapidly evolving AI payloads (multi-turn messages, bilingual JSON extraction fields, per-node LangGraph traces, citations). Fast document queries like `db.call_transcripts.find({ routed_to_human: true })` without rigid schema migrations. |

## LangGraph 8-Agent Workflow

```mermaid
flowchart TD
    S(["START"]) --> A1["1. Customer Calling Agent"]
    A1 -->|"DND blocked"| A8["8. Conversation Summary Agent"]
    A1 -->|"Answered / Turn"| A2["2. Intent Classification Agent"]
    A2 --> A3["3. Bilingual Extraction Agent"]
    A3 -->|"intent == question"| A4["4. RAG Knowledge Agent"]
    A3 -->|"other intents"| A5["5. Risk Assessment Agent"]
    A4 --> A5
    A5 -->|"safety / unknown price / unclear / no answer"| A7["7. Human Escalation Agent"]
    A5 -->|"confirm / cancel / reschedule / dnd"| A6["6. Technician Scheduling Agent"]
    A5 -->|"answered FAQ / retry prompt"| A8
    A6 -->|"requested slot full"| A7
    A6 -->|"done"| A8
    A7 --> A8
    A8 --> E(["END"])
```

## Trade-offs & Current Limitations
- **Offline RAG vs Dense Vector Embeddings:** Uses `rank_bm25` + `scikit-learn` word/char n-gram TF-IDF cosine similarity fused via RRF so the project runs completely offline with zero paid API keys. Dense embeddings (`sentence-transformers` / `pgvector`) can be swapped into `HybridRAGRetriever` with no API contract change.
- **Simulated Telephony:** Does not place real PSTN calls without explicit credentials and authorization. Real Twilio/Exotel callbacks plug straight into `POST /api/v1/webhooks/telephony` with HMAC-SHA256 verification.
- **Rate Limiter & Checkpointer:** In-memory sliding-window limiter and LangGraph `MemorySaver` are ideal for single-instance deployment; multi-replica production deployments should switch to Redis + `PostgresSaver`.
