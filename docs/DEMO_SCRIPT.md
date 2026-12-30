# RepairConnect AI 2.0 — 3-Minute Demo Script

**0:00 – 0:30 | Problem & Architecture (Operations Overview)**
- Open **Operations Overview**. Point out the seeded Shramii scenario: **10 visits tomorrow, 3 skilled technicians, 4 waiting-list customers**.
- Highlight real-time KPIs calculated directly from PostgreSQL & MongoDB (utilization, escalations, latency, DND).

**0:30 – 1:15 | Live Voice AI Call Simulator (Bilingual + Safety)**
- Switch to **Voice AI Simulator**. Show the audio-responsive waveform, HI/EN selector, and DTMF keypad (`1/2/3/7/No Answer`).
- Click **Case 6: Burning Smell!** → highlight the `CRITICAL` safety banner, verified MCB switch-off instructions, immediate human escalation ticket (`HRV-xxxx`), and zero scheduling mutation.
- Click **Hindi Sample** → show `language: "hi"`, `appliance_type: "washing_machine"`, `time_slot_start: "10:00"` extracted as structured JSON.
- Click **Case 7: Unknown Price** → show RAG anti-hallucination guard refusing to guess the repair cost and escalating cleanly.

**1:15 – 1:50 | LangGraph Workflow & Scheduling Guarantees**
- Open **Agent Workflow** → click the burning-smell trace to highlight the exact LangGraph path taken (`calling → intent → extraction → risk → human_escalation → summary`).
- Open **Appointment Calendar** → explain PostgreSQL partial unique index `uq_active_technician_slot` + row-level locking (`SELECT ... FOR UPDATE`). Mention the 6-thread concurrency race test (1 winner, 5 conflicts blocked).

**1:50 – 2:30 | Evaluation Lab, JSONL & LangSmith**
- Open **AI Evaluation Lab** → click **Run Full Evaluation Suite** → show **8/8 mandatory scenarios PASS**, **100% RAG benchmark accuracy**, **14/14 valid Hindi/English/Hinglish JSONL samples**, and both a successful call trace and the intentional failed trace (`eval_intentional_failure_demo:invalid_slot_format`).

**2:30 – 3:00 | Databases & Integration Design**
- Open **Audit & MongoDB** → show the live `db.call_transcripts.find({ "routed_to_human": true })` output and PostgreSQL transactional outbox.
- Open **Health & Settings** → point to live PostgreSQL 16 + MongoDB 7 health checks and the 1-page integration blueprint (`docs/INTEGRATION_DESIGN.md`).
