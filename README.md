# 🎙️ RepairConnect AI 2.0

**Bilingual Multi-Agent Voice AI Simulator & Transactional Technician Scheduling Platform**

Built for the **Shramii AI/ML Intern Assignment (Voice AI Agent)** and engineered as a local, offline-ready agentic AI portfolio project.

> **Offline demo mode (no paid AI API keys):** Runs out-of-the-box with zero paid API keys using a deterministic Hindi/English/Hinglish LangChain adapter, Hybrid RAG (`BM25 + TF-IDF Cosine + RRF`), real PostgreSQL 16, and real MongoDB 7. Optionally switch to OpenAI/Groq + LangSmith Cloud via `.env`.

---

[![CI](https://github.com/deep1037/RepairConnect-AI/actions/workflows/ci.yml/badge.svg)](https://github.com/deep1037/RepairConnect-AI/actions) · [🧪 Verified test report](docs/TEST_REPORT.md) · [🎬 Demo video](docs/demo/repairconnect_ai_3min_demo.mp4) · [📚 Architecture](docs/ARCHITECTURE.md)

> **Scope:** This is a local appointment-scheduling and voice-call simulation. It is not a production telephone service or a claim of production readiness. Browser speech recognition availability depends on the browser; text/DTMF fallback remains available. The committed trace sample is local, not evidence of a LangSmith Cloud run.

![RepairConnect AI local voice simulator](docs/screenshots/voice_simulator_dark.png)

## ✨ Highlights & Capabilities

- **8-Agent LangGraph `StateGraph`** with explicit state, conditional routing, retry handling, `MemorySaver` checkpointing, and human-in-the-loop escalation:
  1. `customer_calling_agent` — IVR prompt (`"Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule."`), DTMF validation, DND opt-out gate.
  2. `intent_classification_agent` — Bilingual intent detection including confirmation→cancellation reversal handling.
  3. `bilingual_extraction_agent` — Structured JSON extraction across **English, Hindi (Devanagari), and Hinglish**.
  4. `rag_knowledge_agent` — Hybrid `BM25` + `TF-IDF` word/char cosine retrieval fused via **Reciprocal Rank Fusion (RRF)** with citations & unknown-price refusal.
  5. `risk_assessment_agent` — Safety hazards, DND compliance, ambiguity detection, and escalation routing.
  6. `technician_scheduling_agent` — **Deterministic** transactional scheduling engine (`SELECT ... FOR UPDATE`, partial unique index, Haversine distance + skill + zone scoring, slot preservation, automatic waitlist promotion).
  7. `human_escalation_agent` — Creates priority `HumanReviewItem` tickets (`HRV-xxxx`) and returns verified safety instructions for electrical hazards.
  8. `conversation_summary_agent` — Operational summary, TTS reply, PostgreSQL `call_responses`, MongoDB `call_transcripts` & `agent_decision_logs`, and LangSmith/local tracing.
- **Interactive Voice AI Call Simulator**: Web Speech API Speech-to-Text, `SpeechSynthesis` TTS (`en-IN` / `hi-IN`), audio-responsive waveform, DTMF keypad (`1`, `2`, `3`, `7`, `No Answer`), text fallback, and one-click presets for all **8 mandatory Shramii cases**.
- **12-Page Enterprise React Dashboard**: Operations Overview, Voice AI Simulator, Interactive Agent Workflow Monitor (SVG LangGraph replay), Appointment Calendar, Technicians, Customers & DND, Smart Waitlist, Human Review Queue, Knowledge Base, AI Evaluation Lab, Audit & MongoDB Inspector, and Health & Settings (light & dark themes).
- **Transactional Booking Conflict Protection**: Enforced at the PostgreSQL engine level with partial unique index `uq_active_technician_slot` + row-level locking, verified by a 6-thread concurrency race test (`1` winner, `5` clean conflicts).
- **Security & Reliability**: JWT auth (`HS256`), `bcrypt` password hashing, HMAC-SHA256 webhook signature verification, `Idempotency-Key` replay protection, transactional outbox, sliding-window rate limiting, correlation IDs, structured JSON logging, and security headers.

---

## 📋 Shramii Assignment Scenario (Seeded Automatically)

- **10 repair visits booked for tomorrow** (`VIS-1001` – `VIS-1010`)
- **3 skilled technicians** (`TECH-01` Rajesh Kumar, `TECH-02` Imran Sheikh, `TECH-03` Suresh Nair)
- **4 waiting-list customers** (`WL-2001` – `WL-2004`)
- **14 validated Hindi, English & Hinglish JSONL examples** in [`data/finetuning/extraction_examples.jsonl`](data/finetuning/extraction_examples.jsonl)

### All 8 Mandatory Test Cases

| # | Scenario | System Behaviour | Verified |
| - | --- | --- | :-: |
| 1 | Presses `7` | Logs `wrong_key`, replays valid menu (`1/2/3`), escalates after repeated invalid keys. | ✅ |
| 2 | Does not answer | Logs `no_answer`, creates follow-up ticket (`no_answer_followup`). | ✅ |
| 3 | Presses `1`, then `"Actually, I will not be home"` | Overrides confirmation to `cancel`, releases slot, auto-promotes compatible waitlist entry. | ✅ |
| 4 | `"Come sometime after lunch, maybe"` | Flags `is_ambiguous=true`, keeps visit pending, escalates to human (`unclear_details`). | ✅ |
| 5 | Requests a slot that is already full | **Preserves original appointment intact**, suggests alternative open slots, escalates (`slot_unavailable`). | ✅ |
| 6 | Reports a burning smell | Immediately bypasses scheduling, creates `CRITICAL` ticket (`burning_smell_safety`), returns verified switch-off/MCB safety alert. | ✅ |
| 7 | `"How much will the repair cost?"` (unknown) | Anti-hallucination guard flags `unknown_price=true`, refuses to invent a quote, mentions ₹299 inspection policy, escalates to human. | ✅ |
| 8 | `"Do not call me again"` | Sets `dnd_enabled=true` in PostgreSQL, emits outbox/audit events, blocks all future calls at the Calling Agent gate. | ✅ |

---

## 🗄️ Why PostgreSQL vs. MongoDB?

- **PostgreSQL 16 (System of Record):** Customers, DND flags, technicians, visits, waiting list, call responses, final schedule, human review queue, outbox events, idempotency keys, and audit logs. Chosen for ACID transactions, foreign keys, row locking, and the partial unique index `uq_active_technician_slot` preventing double-booking.
- **MongoDB 7 (AI Document Store):** Call transcripts, extracted JSON, step-level LangGraph decision logs, custom RAG documents, and evaluation runs. Chosen for nested, variable-length, rapidly evolving AI payloads and fast queries like `db.call_transcripts.find({ "routed_to_human": true })`.

### Required Verification Queries (Run `python scripts/verify_dbs.py`)

**PostgreSQL — Tomorrow's Schedule by Technician:**
```sql
SELECT t.tech_code, t.name AS technician, fs.scheduled_date,
       fs.slot_start, fs.slot_end, v.visit_code, c.name AS customer,
       fs.appliance_type, v.status, fs.one_line_reason
FROM final_schedule fs
JOIN technicians t ON t.id = fs.technician_id
JOIN visits v ON v.id = fs.visit_id
JOIN customers c ON c.id = fs.customer_id
ORDER BY t.tech_code, fs.slot_start;
```

**MongoDB — Cases Routed to a Human:**
```javascript
db.call_transcripts.find({ "routed_to_human": true }).sort({ "updated_at": -1 })
```

---

## 🚀 Quick Start

### Windows (PowerShell / CMD)
```powershell
git clone https://github.com/deep1037/RepairConnect-AI.git
cd RepairConnect-AI
Copy-Item .env.example .env
.\scripts\start_dev.ps1
```
(Or double-click `scripts\start_dev.bat`.)

### Linux / macOS
```bash
git clone https://github.com/deep1037/RepairConnect-AI.git
cd RepairConnect-AI
cp .env.example .env
./scripts/start_dev.sh
```

### Full Stack via Docker Compose
```bash
cp .env.example .env
docker compose --profile full up --build -d
```

- **Dashboard:** http://localhost:5173 (or `:3000` in full Docker profile)
- **FastAPI Swagger Docs:** http://localhost:8000/docs
- **Live Health Check:** http://localhost:8000/api/v1/ready

---

## 🧪 Testing & Verification

The [GitHub Actions run](https://github.com/deep1037/RepairConnect-AI/actions/runs/52727619620) and [dated test report](docs/TEST_REPORT.md) document the verified backend and frontend checks. The six-contender booking-conflict scenario produced one winner and five clean conflicts.

```bash
# Backend (16/16 passing against live PostgreSQL 16 & MongoDB 7)
cd backend && PYTHONPATH=. pytest -v

# Frontend (from repository root, in a separate shell)
cd frontend && npm test && npm run build

# Print required PostgreSQL & MongoDB verification queries
python scripts/verify_dbs.py
```

---

## 📚 Documentation Index
- [One-Page Integration Design](docs/INTEGRATION_DESIGN.md)
- [System Architecture, ER & LangGraph Diagrams](docs/ARCHITECTURE.md)
- [API Reference](docs/API_REFERENCE.md)
- [Actual Test & Evaluation Report](docs/TEST_REPORT.md)
- [3-Minute Demo Script](docs/DEMO_SCRIPT.md)
- [Interview & 20-Min Review Prep](docs/INTERVIEW_PREP.md)
- [Architecture Decision Records](docs/ADR.md)
- [Windows + VS Code Setup](docs/WINDOWS_SETUP.md)
- [Docker Compose Guide](docs/DOCKER_GUIDE.md)
- [Troubleshooting Guide](docs/TROUBLESHOOTING.md)

---

## 💼 Portfolio Project Summary
> **RepairConnect AI 2.0 — Multi-Agent Voice AI & Scheduling Platform** (`Python, FastAPI, LangGraph, LangChain, React, TypeScript, Tailwind CSS, PostgreSQL, MongoDB, Docker, GitHub Actions`)  
> Architected an 8-agent LangGraph orchestration pipeline with bilingual (English/Hindi/Hinglish) structured extraction, hybrid BM25 + TF-IDF RRF RAG with anti-hallucination price refusal, and deterministic PostgreSQL scheduling backed by row-level locks and partial unique indexes preventing conflicting active bookings in the documented concurrent test. Delivered a 12-page React control tower with Voice AI simulation (STT/TTS), live trace replay, HMAC-SHA256 webhooks, idempotency, transactional outbox, 14 validated JSONL examples, and 16/16 automated integration/concurrency tests.
