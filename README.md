# RepairConnect AI

## RepairConnect AI 2.0 console

The original assignment-grade Streamlit simulator is preserved. A new FastAPI + React
operations console is available for recruiter-ready demonstrations:

```powershell
# terminal 1 — API
.\.venv\Scripts\python.exe -m api

# terminal 2 — React console
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`; API documentation is at `http://localhost:8000/docs`.
The console uses real SQLite-backed data and remains fully usable without paid API keys.
See [docs/ARCHITECTURE_2.0.md](docs/ARCHITECTURE_2.0.md) and [docs/API.md](docs/API.md).

**A bilingual multi-agent repair-visit confirmation and technician scheduling simulator.** Built for the Shramii AI/ML Intern Assignment. Uses mock data only; no outbound telephone calls.

## Quick start on Windows (no API key)

1. Install [Python 3.12](https://www.python.org/downloads/) (enable **Add Python to PATH**) and optionally Git.
2. Extract the ZIP in a normal folder (e.g. `C:\Projects\RepairConnect-AI`), open the extracted **RepairConnect-AI** directory in VS Code.
3. Double-click `setup-windows.bat`. It creates a virtual environment, installs packages, creates `.env`, and runs tests.
4. Double-click `start-windows.bat`. Open the address shown in the terminal (usually `http://localhost:8501`).

Alternatively, in VS Code's PowerShell terminal:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m streamlit run app.py
```

The direct virtual environment executable avoids PowerShell activation-policy issues. Install dependencies from the internet on your PC. Keep the terminal open; press Ctrl+C to stop. The project uses real LangGraph and LangChain in both modes.

## What to try

- In **Call simulator**, run the successful confirmation preset.
- Select case 03 and see the 09:00 reservation transfer to waiting customer W01. Case 05 asks for the already-full 09:00 slot and retains the old reservation.
- Case 06 routes a burning-smell report to human review. Case 07 gives no invented repair quote. Case 08 stores opt-out; repeating contact is suppressed.
- Check **Technician schedule**, **Human review** and **Audit records**.
- Run **Test lab** for all 8 cases in a fresh isolated database without changing the current workspace.
- Try a Hindi customer: `समस्या: मशीन घूम नहीं रही; लैंडमार्क: मंदिर; सुबह 9 बजे` (booking B02, key 1).

Default local mode creates 10 visits, 3 technicians, 12 reservable appointment slots, and 4 pre-authorized waiting-list preferences. All names are fictional. "Tomorrow" is calculated in Asia/Kolkata on first seeding and then frozen so repeated demos remain reproducible. To reset **only** SQLite demo data, stop the server and delete `runtime/repairconnect.db` (this removes prior local runs), then restart. Never reset a production database.

## Full assignment mode: PostgreSQL and MongoDB

Install Docker Desktop with WSL2 enabled; start Docker. From this project directory:

```powershell
docker compose up -d
docker compose ps
```

Wait for PostgreSQL's health check and MongoDB startup. Change these lines in your private `.env`:

```env
DATABASE_URL=postgresql://repair:local_demo_password@localhost:5432/repairconnect
MONGODB_URI=mongodb://repair:local_demo_password@localhost:27017/?authSource=admin
MONGO_DATABASE=repairconnect
LLM_MODE=offline
```

These credentials are intentionally local-demo-only; services bind to loopback. Use dedicated accounts and secrets in real deployments. Restart the app, which initializes schemas and seeds the mock dataset once. Then run:

```powershell
.\.venv\Scripts\python.exe -m scripts.live_db_check
```

This verifies a saved MongoDB run and the human-review query. The full project integration was verified against real PostgreSQL 16.2 and MongoDB 7.0.28 servers; see `docs/db-integration-results.json`. The Docker configuration is supplied for Windows but was not launched in Docker Desktop in our test environment.

### Why two databases?

| PostgreSQL | MongoDB |
|---|---|
| Customers, bookings, technicians, waiting list, raw call response and final schedule | Variable-length transcripts, structured extraction output, agent node events, FAQ source, decisions and human handoff flag |
| Referential integrity, unique technician/day/slot, transaction for all schedule changes | Flexible audit document schema and simple indexing of escalation flags |
| Transactional outbox atomically saves a document for delivery | Idempotent upsert by run ID; local outbox retained for recovery |

The SQLite store is a clearly labeled demonstration alternative; it uses the same relational schema and local JSON outbox. If MongoDB is unreachable, the SQL transaction still commits with a durable outbox record; Retry audit delivery sends pending documents. No cross-database atomic transaction is claimed.

**Schedule query** (psql):

```sql
SELECT t.name AS technician, s.service_day, s.slot, v.id AS visit_id,
       c.name AS customer, v.status
FROM schedule s
JOIN technicians t ON t.id = s.technician_id
JOIN visits v ON v.id = s.visit_id
JOIN customers c ON c.id = v.customer_id
WHERE s.service_day = (SELECT value FROM metadata WHERE name='service_day')
ORDER BY t.name, s.slot;
```

**Human-handoff query** (mongosh):

```javascript
use repairconnect
db.agent_runs.find({ human_handoff: true },
  { visit_id: 1, outcome: 1, reason: 1, events: 1 })
```

Actual saved sample/query evidence: `docs/mongodb-sample-document.json`, `docs/postgresql-schedule-result.json`.

## LangGraph, LangChain and RAG

- **Calling agent:** classify 1/2/3, invalid key, no answer, urgent report or opt-out. Save key, customer reply and transcript.
- **Detail agent:** a LangChain Runnable extracts structured JSON in offline mode; live mode invokes a LangChain prompt plus `ChatOpenAI.with_structured_output(Details)`. The Pydantic schema limits allowed slots and intent. Hindi, English and common Hinglish patterns are supported in demo.
- **RAG:** conservative lexical retrieval over authored FAQ and diagnostic price list (`data/faq.json`). Retrieved LangChain Document provides an exact grounded answer and source ID. Unknown repair cost returns a safe refusal plus human handoff; no invented price. This small knowledge base deliberately uses transparent lexical matching rather than an embedding service.
- **Decision agent:** deterministic rules control irreversible actions. Cancellation releases a reservation and fills it from the matching pre-authorized FIFO waitlist. Rescheduling only releases the old slot after availability is verified. Unclear/urgent/full-slot/unknown questions go to a human. No answer and invalid keys preserve the reservation. Opt-out prevents any later automated contact but does not assume booking cancellation.
- **Human handoff node:** produces an auditable queue entry, not a real human notification. Staff would act through the proposed production integration.
- **No double booking:** SQL primary key (technician_id, service_day, slot); UNIQUE visit_id; one transaction serializes all write operations via PostgreSQL advisory lock or SQLite BEGIN IMMEDIATE. Database constraint is a final guard. Same run ID replays its prior result; mismatched payload is rejected.

### Optional model key (real LangChain model calls)

Set `LLM_MODE=live`, `OPENAI_API_KEY=...` and a supported structured-output `OPENAI_MODEL` in .env. The project has no bundled or free API key. If the API fails, the detail agent records the exception type and hands off rather than inventing results. Keep all credentials private. The offline extractor is deliberately limited; unfamiliar phrasing and incomplete facts are escalated, not guessed. Live provider inference was not exercised here because no API key was supplied.

### Generate the 2 real LangSmith traces

1. Create/sign into your own LangSmith account and generate a tracing API key.
2. Set in .env:
   ```env
   LANGSMITH_TRACING=true
   LANGSMITH_API_KEY=your_key_here
   LANGSMITH_PROJECT=repairconnect-ai
   ```
3. From the VS Code terminal:
   ```powershell
   .\.venv\Scripts\python.exe -m scripts.langsmith_traces
   ```
4. Open the project in LangSmith and inspect the real successful and intentionally failed traces. To generate share links for just the two **mock** runs, explicitly run the same command with `--share`. This publishes the selected trace contents to anyone with the resulting links. The script checks both run outcomes and writes `docs/LANGSMITH_LINKS.md`.
5. Submit those links, not the local JSON evidence. Live LangSmith links require your key and were not generated here. The failure intentionally injects a waitlist-write exception into a real transaction, then checks that it rolls back.

## Tests and evidence

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m scripts.generate_evidence
```

See `docs/TEST_RESULTS.md` and `docs/test-results.json` for required scenarios; `docs/pytest-output.txt` for the actual suite; `data/training.jsonl` for ten reviewed Hindi/English instruction/output examples (no model training). `docs/local-success-run.json` and `docs/local-failure-run.json` are local evidence, not hosted traces. `docs/flow-diagram.pdf` and `docs/integration-design.pdf` cover the architecture and production integration design. `docs/DEMO_SCRIPT.md` gives a 3-minute live walkthrough.

## Repository structure

```text
app.py                     Streamlit dashboard
repairconnect/
  config.py                environment config
  graph.py                 LangGraph state, nodes, routes and decisions
  extraction.py            Pydantic schema + LangChain extraction
  rag.py                   grounded FAQ retrieval
  storage.py               PostgreSQL / SQLite + Mongo outbox
  service.py               transaction boundary + idempotency
  scenarios.py             shared assignment fixtures
data/                      seed, schema, FAQ and JSONL
scripts/                   evidence, live DB check, LangSmith traces
tests/                     logic, scheduling, rollback and dashboard tests
docs/                      diagrams, evidence and demo / review notes
compose.yaml               local PostgreSQL and MongoDB
setup-windows.bat          one-time setup
start-windows.bat          launch Streamlit
```

## Create your GitHub repository

Install Git and sign into GitHub. Create a new empty repository named `RepairConnect-AI` (do not add an initial README). From this folder:

```powershell
git init
git add .
git commit -m "Build bilingual repair visit agent workflow"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/RepairConnect-AI.git
git push -u origin main
```

Before pushing, run `git status` and confirm `.env` and `runtime/` are ignored. GitHub repository creation/push is not performed here because account access isn't established. Add your real LangSmith links and prepare your demo, then share your repository URL with reviewers.

## Scope and production limitations

This is a 2-day prototype, not a real calling service. No phone numbers are used. It assumes fixed appointment durations and technicians who can service every mock appliance. Waitlist preferences are pre-authorized; real bookings require acceptance/expiration. Offline bilingual parsing is rule-based, not a general natural-language model. The database write lock is intentionally coarse for the small dataset; production should extract outside scheduling transactions, scope locks and support retries, durable webhook input and independent workers. The integration PDF is a design only. Add authentication, rate limits, encrypted secrets, consent checks, privacy-preserving logging, operational monitoring and a real human ticket integration before deployment.
