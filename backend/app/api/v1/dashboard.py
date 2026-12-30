from collections import Counter
from datetime import datetime, timezone
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import (
    CallResponse,
    Customer,
    FinalSchedule,
    HumanReviewItem,
    Technician,
    Visit,
    WaitingListEntry,
)
from app.db.mongo import list_call_transcripts
from app.db.postgres import get_db
from app.db.seed import get_tomorrow

router = APIRouter(prefix="/dashboard", tags=["Dashboard Analytics"])


@router.get("/overview")
def dashboard_overview(db: Session = Depends(get_db)):
    """Calculates all metrics directly from real PostgreSQL and MongoDB records."""
    tomorrow = get_tomorrow()
    visits = db.scalars(select(Visit)).all()
    calls = db.scalars(select(CallResponse)).all()
    techs = db.scalars(select(Technician).where(Technician.is_active.is_(True))).all()
    waitlist = db.scalars(select(WaitingListEntry)).all()
    reviews = db.scalars(select(HumanReviewItem)).all()
    customers = db.scalars(select(Customer)).all()
    final_rows = db.scalars(select(FinalSchedule)).all()

    total_calls = len(calls)
    status_counts = Counter(v.status for v in visits)
    call_type_counts = Counter(c.response_type for c in calls)
    lang_counts = Counter(c.detected_language for c in calls)

    confirmations = call_type_counts.get("confirmed", 0) + call_type_counts.get("confirm", 0)
    cancellations = call_type_counts.get("cancel", 0) + call_type_counts.get("cancelled", 0)
    reschedules = call_type_counts.get("reschedule", 0) + call_type_counts.get("rescheduled", 0)
    escalated_calls = sum(1 for c in calls if c.routed_to_human)

    total_capacity = sum(t.max_daily_visits for t in techs) or 1
    active_visits = sum(
        1
        for v in visits
        if v.scheduled_date == tomorrow
        and v.status in ("pending_confirmation", "confirmed", "rescheduled", "escalated_human")
    )
    promoted_waitlist = sum(1 for w in waitlist if w.status == "promoted")
    total_waitlist = len(waitlist) or 1
    avg_latency = round(
        sum(c.latency_ms for c in calls) / total_calls, 2
    ) if total_calls else 0.0

    # Per-technician utilization
    tech_load = []
    for t in techs:
        assigned = sum(1 for r in final_rows if r.technician_id == t.id)
        tech_load.append(
            {
                "tech_code": t.tech_code,
                "name": t.name,
                "assigned": assigned,
                "capacity": t.max_daily_visits,
                "utilization_pct": round((assigned / max(1, t.max_daily_visits)) * 100, 1),
                "rating": t.rating,
                "zones": t.zones,
            }
        )

    # Appliance breakdown
    appliance_counts = Counter(v.appliance_type for v in visits)

    # Recent activity from MongoDB transcripts
    try:
        recent_transcripts = list_call_transcripts(limit=8)
    except Exception:
        recent_transcripts = []

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "schedule_date": tomorrow.isoformat(),
        "data_source": "live_postgres_and_mongodb",
        "demo_dataset_note": "Seeded with fictional Shramii scenario (10 visits, 3 technicians, 4 waitlist). Metrics below are calculated live from actual DB records.",
        "kpis": {
            "total_visits": len(visits),
            "active_tomorrow_visits": active_visits,
            "total_calls": total_calls,
            "successful_confirmations": confirmations,
            "cancellation_rate_pct": round((cancellations / total_calls) * 100, 1) if total_calls else 0.0,
            "rescheduling_rate_pct": round((reschedules / total_calls) * 100, 1) if total_calls else 0.0,
            "technician_utilization_pct": round((active_visits / total_capacity) * 100, 1),
            "waitlist_waiting": sum(1 for w in waitlist if w.status == "waiting"),
            "waitlist_promoted": promoted_waitlist,
            "waitlist_conversion_pct": round((promoted_waitlist / total_waitlist) * 100, 1) if waitlist else 0.0,
            "human_escalation_rate_pct": round((escalated_calls / total_calls) * 100, 1) if total_calls else 0.0,
            "open_human_reviews": sum(1 for r in reviews if r.status in ("open", "in_progress")),
            "avg_agent_latency_ms": avg_latency,
            "dnd_customers": sum(1 for c in customers if c.dnd_enabled),
            "task_completion_rate_pct": round(
                ((total_calls - sum(1 for c in calls if c.response_type == "error")) / total_calls) * 100, 1
            ) if total_calls else 100.0,
        },
        "charts": {
            "visit_status_breakdown": [{"status": k, "count": v} for k, v in status_counts.items()],
            "call_intent_breakdown": [{"intent": k, "count": v} for k, v in call_type_counts.items()],
            "language_distribution": [{"language": k, "count": v} for k, v in lang_counts.items()],
            "appliance_breakdown": [{"appliance": k, "count": v} for k, v in appliance_counts.items()],
            "technician_utilization": tech_load,
        },
        "recent_transcripts": recent_transcripts,
    }
