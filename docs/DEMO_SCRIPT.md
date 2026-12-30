# Three-minute demo recording script

This is a timed narration guide for your own screen recording (e.g. Windows Xbox Game Bar or OBS). Avoid showing .env or credentials. The supplied video is a captioned evidence walkthrough, not a recording of the live Streamlit browser.

| Time | What to show | Narration |
|---|---|---|
| 0:00–0:20 | Opening dashboard and metrics | "RepairConnect is a simulated bilingual AI system for ten repair bookings, three technicians and four waiting-list customers. I use actual LangGraph for routing and LangChain for structured extraction." |
| 0:20–0:45 | Run successful confirmation; expand JSON | "The calling agent records the key. The detail agent asks for problem, landmark and exact time. The decision agent confirms the existing slot. All decisions have reasons." |
| 0:45–1:05 | Run B03 change-of-mind and schedule | "A later cancellation overrides the initial confirmation. In one transaction I release the slot and assign the oldest matching waiting-list customer. SQL unique constraints prevent double booking." |
| 1:05–1:30 | Run full slot and urgent cases | "A full requested slot preserves the existing reservation. A burning smell is not routine scheduling: it is passed to a human." |
| 1:30–1:50 | Run unknown price; then opt-out | "The FAQ retrieval cannot support an exact repair cost, so the agent refuses to invent one. Opt-out persists and suppresses any future automated contact." |
| 1:50–2:15 | Schedule query, Mongo record, handoff query | "PostgreSQL stores relational bookings and enforces uniqueness. MongoDB stores flexible transcripts and node decisions. A durable outbox retries audit delivery if MongoDB is down." |
| 2:15–2:40 | Test Lab; tests & JSONL | "All eight required scenarios pass. The additional tests check concurrency, rollback, bilingual extraction, idempotency and dashboard. Ten JSONL examples are included; no model training is needed." |
| 2:40–3:00 | Open your real LangSmith traces; architecture | "Here is one successful trace and one intentionally failed waitlist-write trace whose transaction rolls back. This proposed integration accepts signed webhooks and reports schedules and human cases back to the existing platform." |

Record your own screen when possible to include your actual LangSmith trace links and your spoken explanation.
