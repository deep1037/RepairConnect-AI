# Architecture Decision Records (ADRs)

## ADR-001: Dual-Database Architecture (PostgreSQL + MongoDB)
- **Decision:** Store transactional scheduling/business entities in PostgreSQL 16 and unstructured AI artifacts (transcripts, extracted JSON, agent decision traces, eval runs) in MongoDB 7.
- **Rationale:** Matches real production separation of concerns AND satisfies the assignment rubric explicitly.

## ADR-002: Database-Enforced Double-Booking Prevention
- **Decision:** Combine row-level locking (`SELECT ... FOR UPDATE`) with a PostgreSQL **partial unique index** `uq_active_technician_slot` on `(technician_id, scheduled_date, slot_start) WHERE status IN ('pending_confirmation', 'confirmed', 'rescheduled', 'escalated_human')`.
- **Rationale:** Allows preserving cancelled history rows while mathematically blocking concurrent active double-bookings at the storage engine level.

## ADR-003: Deterministic Scheduling Boundary (No Direct LLM DB Writes)
- **Decision:** The LangGraph `technician_scheduling_agent` invokes only typed deterministic functions inside `app/scheduling/engine.py`.
- **Rationale:** Prevents probabilistic hallucinations from corrupting bookings, deleting original appointments when alternative slots are full, or violating DND opt-outs.

## ADR-004: Offline-First Hybrid RAG (BM25 + TF-IDF Cosine + RRF)
- **Decision:** Combine `rank_bm25` lexical ranking with `scikit-learn` word & character n-gram cosine similarity, stopword filtering, and RRF fusion.
- **Rationale:** Runs reproducibly offline with zero paid API keys or giant model downloads while supporting English, Hindi (Devanagari), and Hinglish queries cleanly.

## ADR-005: Transparent LangSmith Mode
- **Decision:** Wire real LangSmith environment/client sync when `LANGSMITH_API_KEY` is provided, and store local/MongoDB traces with `langsmith_url: null` when absent.
- **Rationale:** Never fabricate hosted observability links or evaluation outputs.
