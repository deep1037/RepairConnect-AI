# RepairConnect API

FastAPI exposes interactive Swagger documentation at `/docs` and the OpenAPI schema at
`/openapi.json`.

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/health` | Liveness and current offline/live mode |
| GET | `/api/v1/overview` | Real schedule, visit, waitlist and operational metrics |
| POST | `/api/v1/calls/process` | Idempotent call simulation through LangGraph |
| GET | `/api/v1/calls/{run_id}` | Retrieve persisted audit trace |
| GET | `/api/v1/review-queue` | Human-handoff queue |
| POST | `/api/v1/knowledge/query` | Grounded FAQ lookup with known/source fields |
| GET | `/api/v1/evaluations/assignment` | Mandatory assignment scenario catalog |
| WS | `/ws/events` | Live completion events for connected consoles |

Set `API_KEY` to require `Authorization: Bearer <key>`. Set `CORS_ORIGINS` to a comma-
separated allowlist. Never put real secrets in `.env.example` or source control.
