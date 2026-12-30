# 20-minute technical review — explain it yourself

## The 90-second overview
A customer receives a mock 1/2/3 prompt; I preserve the original response. The LangGraph router sends confirm/reschedule to a validated detail extractor, cancellation directly to the decision logic. Optional FAQ retrieval returns a known document answer or escalates. The decision agent applies deterministic booking rules inside an SQL transaction. Postgres protects technician/slot uniqueness; Mongo stores transcript and structured audit. I use SQLite and a LangChain offline Runnable for a reproducible no-key demo. An actual LLM can be enabled for more flexible language extraction, without giving it write access to the database.

## What to understand
| Reviewer question | Answer in your own words |
|---|---|
| Why LangGraph rather than a single prompt? | Named stateful nodes, explicit conditional routes, predictable side effects, inspectable human handoff. |
| What is state? | TypedDict containing the visit, key, reply, intent, parsed Details, transcript, events, RAG source, outcome and reason. Each node returns updates. |
| What does LangChain do? | Runnable offline extraction and retrieval, plus ChatPromptTemplate with a structured-output ChatOpenAI model in live mode. Pydantic validates shape. |
| Is the default an LLM? | No. Offline parsing is deterministic and limited; model inference is optional. Real orchestration still runs. |
| How does RAG work here? | Search small authored FAQ with conservative lexical topic matching, return exact document-backed answer and source ID. No hit means human handoff. No external knowledge. |
| What is a hallucination? | Unsupported model output; keep price answers grounded and never let the model allocate slots directly. |
| What prevents a race? | Advisory lock / BEGIN IMMEDIATE encloses availability check and SQL write. A unique composite key is the database guard; duplicate reservation insert fails. |
| Why preserve an original slot when the requested one is full? | Otherwise a customer can lose an existing booking without securing an alternative. |
| How is waitlist fairness handled? | FIFO by priority among customers with a matching time and pre-authorized preference. |
| Why MongoDB plus PostgreSQL? | Relational consistency vs flexible, evolving audit documents. The outbox makes cross-database delivery recoverable. |
| What if MongoDB fails? | SQL commits call, schedule and outbox together; idempotent upsert on retry using the run ID. |
| What if model/API fails? | Catch the error and route the case to a human; no invented details. |
| What if a webhook is duplicated? | The event ID becomes run_id; exact duplicates return prior output, conflicting duplicate ID is refused. |
| What if the customer says stop calling? | Save durable opt-out on customer and gate entry before greeting. Do not infer booking cancellation. |
| How are ambiguous/urgent cases handled? | Preserve held reservation; alert a human rather than confirm; urgent message avoids technical repair instructions. |
| How do you test failure? | Inject waitlist-write exception after reservation deletion, assert rollback leaves schedule and call rows unchanged. Send failure trace via LangSmith. |
| Why not real telephony? | Assignment explicitly accepts text simulation; no consent/phone setup necessary. |
| What changes at scale? | Durable ingress, authenticated webhooks, async extraction outside locks, per-slot locks, outbox worker, PII retention, operations and human ticket APIs. |

## Practice
1. Trace case 3 line by line through graph.py, service.py and fill_waiting.
2. Explain the PRIMARY KEY and UNIQUE visit_id in schema.sql.
3. Show how test_concurrency_no_overbooking creates three requests for two available places.
4. Open a Mongo audit and walk through details, events, source and human_handoff.
5. Explain one tradeoff you made: transparent offline fallback and fixed mock time slots.
