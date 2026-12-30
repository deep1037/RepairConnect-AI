# RepairConnect AI 2.0 architecture

## Runtime topology

```text
React + TypeScript console :5173
          │ REST / WebSocket
          ▼
FastAPI boundary :8000 ─────────────── OpenAPI /health /api/v1/*
          │
          ▼
RepairService → LangGraph state machine
  calling → detail extraction → optional RAG → deterministic decision → human handoff
          │                         │
          ▼                         ▼
  SQLite demo / PostgreSQL     local FAQ / optional LangChain provider
          │
          ▼
Transactional audit outbox → optional MongoDB agent_runs collection
```

## Safety boundaries

- The LLM can extract structured details, but it cannot directly mutate schedules.
- Scheduling decisions are deterministic and committed inside one transaction.
- Unique technician/day/slot constraints are the final double-booking guard.
- Unknown prices, urgent signals, ambiguous details, and provider failures route to human review.
- `API_KEY` enables bearer authentication; absent credentials keep the offline demo frictionless.
- `run_id` is an idempotency key. Reusing it with a different payload is rejected.

## Agent responsibilities

The existing graph contains the independently observable calling, detail, RAG, decision,
and human-handoff nodes. The workflow events are persisted in the audit document. The
API exposes those traces without inventing analytics. Conversation summary and voice
capture remain UI/integration extension points because no paid telephony or speech
credentials are bundled with the assignment.

## Local development

```powershell
\.venv\Scripts\python.exe -m api
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. The original Streamlit application remains available with
`\.venv\Scripts\python.exe -m streamlit run app.py`.
