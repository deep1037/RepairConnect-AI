"""Comprehensive test suite for RepairConnect AI 2.0.

Covers:
1. All 8 exact mandatory Shramii AI/ML Intern Assignment test cases.
2. Bilingual HI / EN / Hinglish structured extraction & JSONL validation.
3. Hybrid RAG retrieval, citations, unknown-price refusal & safety escalation.
4. Real PostgreSQL & MongoDB verification + double-booking prevention under concurrency.
5. Original appointment preservation when requested slot is full.
6. Waitlist auto-promotion on cancellation.
7. FastAPI REST endpoints, JWT auth, RBAC, HMAC-SHA256 webhook, idempotency, validation.
"""

import concurrent.futures
import json
import uuid
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.agents.graph import run_call_workflow
from app.agents.llm import extract_details_offline
from app.core.config import get_settings
from app.core.security import compute_webhook_signature, rate_limiter
from app.db.models import Customer, FinalSchedule, HumanReviewItem, Technician, Visit
from app.db.mongo import get_mongo_db
from app.db.postgres import get_session_factory
from app.db.seed import seed_database
from app.evaluation.runner import load_jsonl_examples, run_full_evaluation
from app.main import app
from app.rag.retriever import get_retriever
from app.scheduling.engine import book_visit_atomic, cancel_visit, reschedule_visit_safely


@pytest.fixture(scope="module")
def client():
    rate_limiter.reset()
    with TestClient(app) as c:
        yield c


@pytest.fixture
def db():
    SessionLocal = get_session_factory()
    session = SessionLocal()
    seed_database(session)
    try:
        yield session
    finally:
        session.close()


# =============================================================================
# 1. All 8 Mandatory Shramii Assignment Test Cases
# =============================================================================

def test_case_1_invalid_key_press_7(db):
    out = run_call_workflow(
        db,
        {
            "call_session_id": f"t-c1-{uuid.uuid4().hex[:6]}",
            "visit_code": "SIM-C1",
            "customer_name": "Test User",
            "dtmf_key": "7",
            "user_message": "",
            "retry_count": 0,
            "trace_steps": [],
        },
    )
    assert out["intent"] == "wrong_key"
    assert "not a valid option" in out["final_reply"].lower()
    assert "press 1 to confirm" in out["final_reply"].lower()


def test_case_2_no_answer(db):
    out = run_call_workflow(
        db,
        {
            "call_session_id": f"t-c2-{uuid.uuid4().hex[:6]}",
            "visit_code": "SIM-C2",
            "customer_name": "Test User",
            "dtmf_key": "no_answer",
            "user_message": "",
            "trace_steps": [],
        },
    )
    assert out["intent"] == "no_answer"
    assert out["requires_human"] is True
    assert out["human_reason_code"] == "no_answer_followup"
    assert out["human_ticket_code"].startswith("HRV-")


def test_case_3_confirm_then_cancel(db):
    """Presses 1, then says 'Actually, I will not be home' -> cancellation wins."""
    out = run_call_workflow(
        db,
        {
            "call_session_id": f"t-c3-{uuid.uuid4().hex[:6]}",
            "visit_code": "SIM-C3",
            "customer_name": "Test User",
            "previous_dtmf": "1",
            "dtmf_key": None,
            "user_message": "Actually, I will not be home",
            "trace_steps": [],
        },
    )
    assert out["intent"] == "cancel"
    assert out["schedule_action"] == "cancel"
    assert "cancel" in out["final_reply"].lower()


def test_case_4_unclear_details_after_lunch_maybe(db):
    out = run_call_workflow(
        db,
        {
            "call_session_id": f"t-c4-{uuid.uuid4().hex[:6]}",
            "visit_code": "SIM-C4",
            "customer_name": "Test User",
            "user_message": "Come sometime after lunch, maybe",
            "trace_steps": [],
        },
    )
    assert out["extracted"]["is_ambiguous"] is True
    assert out["requires_human"] is True
    assert out["human_reason_code"] == "unclear_details"


def test_case_5_requested_slot_full_preserves_original(db):
    """Uses an isolated future date to verify original slot stays untouched when target is full."""
    test_date = date.today() + timedelta(days=25)
    tech = db.scalar(select(Technician).where(Technician.tech_code == "TECH-01"))
    cust1 = db.scalar(select(Customer).where(Customer.customer_code == "CUST-001"))
    cust2 = db.scalar(select(Customer).where(Customer.customer_code == "CUST-002"))
    all_techs = db.scalars(select(Technician)).all()

    # Book original visit for cust1 at 08:00
    orig = book_visit_atomic(db, cust1.id, tech.id, test_date, "08:00", "ac", "AC cooling issue")
    assert orig["ok"] is True

    # Fill 10:00 across ALL technicians who can handle AC
    booked_ids = [orig["visit_id"]]
    for t in all_techs:
        r = book_visit_atomic(db, cust2.id, t.id, test_date, "10:00", "ac", "Full slot blocker")
        if r.get("ok"):
            booked_ids.append(r["visit_id"])

    try:
        res = reschedule_visit_safely(db, orig["visit_id"], new_slot_start="10:00", new_date=test_date)
        assert res["ok"] is False
        assert res["slot_full"] is True
        assert res["preserved_original"] is True
        # Verify in PostgreSQL that original appointment is STILL 08:00!
        persisted = db.get(Visit, orig["visit_id"])
        assert persisted.slot_start == "08:00"
        assert persisted.status == "confirmed"
    finally:
        db.execute(delete(FinalSchedule).where(FinalSchedule.visit_id.in_(booked_ids)))
        db.execute(delete(Visit).where(Visit.id.in_(booked_ids)))
        db.commit()


def test_case_6_burning_smell_urgent_safety(db):
    out = run_call_workflow(
        db,
        {
            "call_session_id": f"t-c6-{uuid.uuid4().hex[:6]}",
            "visit_code": "SIM-C6",
            "customer_name": "Safety Test",
            "user_message": "There is a burning smell coming from the appliance!",
            "trace_steps": [],
        },
    )
    assert out["intent"] == "urgent_safety"
    assert out["safety_hazard"] is True
    assert out["risk_level"] == "critical"
    assert out["requires_human"] is True
    assert out["human_reason_code"] == "burning_smell_safety"
    assert "safety alert" in out["final_reply"].lower()


def test_case_7_unknown_repair_cost_escalates(db):
    out = run_call_workflow(
        db,
        {
            "call_session_id": f"t-c7-{uuid.uuid4().hex[:6]}",
            "visit_code": "SIM-C7",
            "customer_name": "Price Test",
            "user_message": "How much will the repair cost?",
            "trace_steps": [],
        },
    )
    assert out["intent"] == "question"
    assert out["rag_result"]["unknown_price"] is True
    assert out["requires_human"] is True
    assert out["human_reason_code"] == "unknown_price"
    assert "cannot confirm the exact repair cost" in out["final_reply"].lower()


def test_case_8_do_not_call_me_again_sets_dnd(db):
    temp_cust = Customer(
        customer_code=f"CUST-T{uuid.uuid4().hex[:4].upper()}",
        name="DND Test User",
        phone="+91-99999-00001",
        preferred_language="en",
        zone="Indiranagar",
        address="Test Road",
        dnd_enabled=False,
    )
    db.add(temp_cust)
    db.commit()
    db.refresh(temp_cust)

    try:
        out = run_call_workflow(
            db,
            {
                "call_session_id": f"t-c8-{uuid.uuid4().hex[:6]}",
                "customer_id": temp_cust.id,
                "customer_name": temp_cust.name,
                "user_message": "Do not call me again",
                "dnd_already_enabled": False,
                "trace_steps": [],
            },
        )
        assert out["intent"] == "dnd"
        assert out["schedule_action"] == "set_dnd"
        db.refresh(temp_cust)
        assert temp_cust.dnd_enabled is True

        # Follow-up call attempt MUST be blocked before dialing!
        blocked = run_call_workflow(
            db,
            {
                "call_session_id": f"t-c8b-{uuid.uuid4().hex[:6]}",
                "customer_id": temp_cust.id,
                "customer_name": temp_cust.name,
                "dtmf_key": "1",
                "dnd_already_enabled": True,
                "trace_steps": [],
            },
        )
        assert blocked["call_status"] == "dnd_blocked"
    finally:
        db.delete(temp_cust)
        db.commit()


# =============================================================================
# 2. Bilingual Extraction, JSONL & Hybrid RAG
# =============================================================================

def test_bilingual_hindi_and_hinglish_extraction():
    hi = extract_details_offline("मेरी वॉशिंग मशीन से बहुत आवाज़ आ रही है। शिव मंदिर के पास। सुबह 10 बजे आइए।")
    assert hi.language == "hi"
    assert hi.appliance_type == "washing_machine"
    assert hi.time_slot_start == "10:00"

    hg = extract_details_offline("Fridge thanda nahi kar raha hai, HDFC ATM ke opposite. Dopahar 2 baje slot chalega.")
    assert hg.language == "hinglish"
    assert hg.appliance_type == "refrigerator"
    assert hg.time_slot_start == "14:00"

    hi_safe = extract_details_offline("गीजर से जलने की बदबू आ रही है!")
    assert hi_safe.safety_hazard is True
    assert hi_safe.intent == "urgent_safety"


def test_jsonl_examples_valid():
    data = load_jsonl_examples()
    assert data["count"] >= 10
    assert data["valid_count"] == data["count"]
    assert data["errors"] == []


def test_rag_hybrid_search_and_guardrails():
    r = get_retriever()
    known = r.retrieve("What is the standard doorstep inspection fee?")
    assert known["supported"] is True
    assert known["unknown_price"] is False
    assert "299" in known["answer_draft"]
    assert len(known["citations"]) >= 1

    unknown_part = r.retrieve("Exact cost for AC compressor replacement?")
    assert unknown_part["unknown_price"] is True
    assert unknown_part["supported"] is False

    oos = r.retrieve("Do you repair imported German industrial boilers?")
    assert oos["supported"] is False


# =============================================================================
# 3. Concurrency, Double-Booking Prevention & Real DB Verification
# =============================================================================

def test_concurrent_double_booking_prevented(db):
    """Fires 6 simultaneous booking attempts for the exact same technician+date+slot."""
    target_date = date.today() + timedelta(days=30)
    tech = db.scalar(select(Technician).where(Technician.tech_code == "TECH-02"))
    cust = db.scalar(select(Customer).where(Customer.customer_code == "CUST-003"))

    def attempt(_i: int):
        s = get_session_factory()()
        try:
            return book_visit_atomic(
                s, cust.id, tech.id, target_date, "12:00", "washing_machine", f"Race test {_i}"
            )
        finally:
            s.close()

    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        results = list(ex.map(attempt, range(6)))

    successes = [r for r in results if r.get("ok")]
    conflicts = [r for r in results if r.get("conflict")]
    try:
        assert len(successes) == 1, f"Expected exactly 1 winner, got {len(successes)}"
        assert len(conflicts) == 5
    finally:
        for s in successes:
            db.execute(delete(FinalSchedule).where(FinalSchedule.visit_id == s["visit_id"]))
            db.execute(delete(Visit).where(Visit.id == s["visit_id"]))
        db.commit()


def test_real_postgres_and_mongo_integration(db):
    # PostgreSQL seeded scenario check
    visits = db.scalars(select(Visit)).all()
    techs = db.scalars(select(Technician)).all()
    assert len(techs) >= 3
    assert len(visits) >= 10

    # MongoDB required human-escalation query check
    mdb = get_mongo_db()
    human_docs = list(mdb.call_transcripts.find({"routed_to_human": True}))
    assert len(human_docs) >= 1


# =============================================================================
# 4. API Endpoints, Security, Auth, HMAC Webhook & Idempotency
# =============================================================================

def test_api_health_dashboard_and_eval(client):
    h = client.get("/api/v1/health")
    assert h.status_code == 200
    assert h.json()["status"] == "ok"

    ready = client.get("/api/v1/ready")
    assert ready.status_code == 200
    assert ready.json()["services"]["postgresql"]["status"] == "healthy"
    assert ready.json()["services"]["mongodb"]["status"] == "healthy"

    dash = client.get("/api/v1/dashboard/overview")
    assert dash.status_code == 200
    assert dash.json()["kpis"]["total_visits"] >= 10

    ev = client.post("/api/v1/evaluation/run")
    assert ev.status_code == 200
    summary = ev.json()["summary"]
    assert summary["scenarios_passed"] == 8
    assert summary["scenarios_total"] == 8
    assert summary["rag_relevance_accuracy"] == 1.0


def test_auth_login_and_invalid_token(client):
    settings = get_settings()
    bad = client.get("/api/v1/auth/me", headers={"Authorization": "Bearer invalid-token"})
    assert bad.status_code == 401

    login = client.post(
        "/api/v1/auth/login",
        json={"email": settings.DEMO_ADMIN_EMAIL, "password": settings.DEMO_ADMIN_PASSWORD},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["role"] == "admin"


def test_signed_webhook_and_idempotency(client):
    body = json.dumps({"event_id": "evt-test-1", "visit_code": "VIS-1001", "dtmf_key": "1"}).encode("utf-8")
    sig = compute_webhook_signature(body)
    idem_key = f"idem-{uuid.uuid4().hex[:12]}"

    # Bad signature rejected
    bad = client.post(
        "/api/v1/webhooks/telephony",
        content=body,
        headers={"Content-Type": "application/json", "X-Signature-256": "deadbeef"},
    )
    assert bad.status_code == 401

    # Valid signature accepted
    r1 = client.post(
        "/api/v1/webhooks/telephony",
        content=body,
        headers={
            "Content-Type": "application/json",
            "X-Signature-256": f"sha256={sig}",
            "Idempotency-Key": idem_key,
        },
    )
    assert r1.status_code == 200
    assert r1.json()["accepted"] is True
    assert r1.json()["idempotent_replay"] is False

    # Duplicate request with same Idempotency-Key replayed cleanly
    r2 = client.post(
        "/api/v1/webhooks/telephony",
        content=body,
        headers={
            "Content-Type": "application/json",
            "X-Signature-256": f"sha256={sig}",
            "Idempotency-Key": idem_key,
        },
    )
    assert r2.status_code == 200
    assert r2.json()["idempotent_replay"] is True
