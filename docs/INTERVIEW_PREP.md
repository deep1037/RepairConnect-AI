# Interview & 20-Minute Review Preparation Guide

## Key Questions & Crisp Engineering Answers

**1. Why not let the LLM write directly to PostgreSQL?**
An LLM is probabilistic. Double-booking prevention, slot preservation, DND legal opt-outs, and waitlist promotion are irreversible invariants. Our `technician_scheduling_agent` only calls deterministic Python functions inside `app/scheduling/engine.py` guarded by `SELECT ... FOR UPDATE` and PostgreSQL partial unique index `uq_active_technician_slot`.

**2. How do you guarantee a technician slot cannot be booked twice under concurrency?**
Two layers: (a) pessimistic row locking in transactions, and (b) database-engine enforcement via:
```sql
CREATE UNIQUE INDEX uq_active_technician_slot
ON visits (technician_id, scheduled_date, slot_start)
WHERE technician_id IS NOT NULL
  AND status IN ('pending_confirmation', 'confirmed', 'rescheduled', 'escalated_human');
```
We prove this with a 6-thread `ThreadPoolExecutor` test in `tests/test_suite.py` (`1` winner, `5` clean conflicts).

**3. Why use BOTH PostgreSQL and MongoDB?**
PostgreSQL holds relational operational state needing ACID transactions, foreign keys, and SQL `JOIN` reporting. MongoDB stores flexible nested AI artifacts (multi-turn transcripts, extracted JSON, step-level agent traces, custom RAG docs, evaluation runs) so schema evolution never blocks AI iteration.

**4. How do you prevent RAG from hallucinating repair prices?**
Our `HybridRAGRetriever` combines `rank_bm25` lexical search with `scikit-learn` word + character n-gram TF-IDF cosine similarity fused via Reciprocal Rank Fusion (RRF), stopword filtering, and explicit confidence gating (`semantic >= 0.12`, `bm25 >= 2.5`). For price queries without an explicit fixed-fee service match (e.g. `"How much will the repair cost?"` or `"compressor replacement"`), `unknown_price=True` forces honest refusal and escalates to a human specialist.

**5. How does the system handle confirmation followed by cancellation (Case 3)?**
The graph carries `previous_dtmf` in `RepairConnectState`. When `previous_dtmf == "1"` and the customer later says `"Actually, I will not be home"`, `intent_classification_agent` overrides confirmation to `cancel`, releases the slot, and automatically promotes the highest-priority compatible waiting-list entry.

**6. How does offline mode compare to live LLM mode?**
`app/agents/llm.py` supports real LangChain `ChatOpenAI` / Groq models with `with_structured_output(ExtractedDetails)` when API keys are supplied, and falls back transparently to a deterministic bilingual HI/EN/Hinglish parser with the exact same Pydantic output contract when running offline — zero fabricated cloud results.
