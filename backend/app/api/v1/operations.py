import uuid
from datetime import date, datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import (
    AuditLog,
    Customer,
    FinalSchedule,
    HumanReviewItem,
    Technician,
    Visit,
    WaitingListEntry,
)
from app.db.postgres import get_db
from app.db.seed import get_tomorrow
from app.scheduling.engine import (
    TIME_SLOTS,
    book_visit_atomic,
    cancel_visit,
    confirm_visit,
    promote_waitlist_for_slot,
    reschedule_visit_safely,
    slot_end_for,
)
from app.schemas.api import (
    CustomerCreateRequest,
    CustomerDndRequest,
    ReviewUpdateRequest,
    TechnicianCreateRequest,
    VisitCancelRequest,
    VisitCreateRequest,
    VisitRescheduleRequest,
    WaitlistCreateRequest,
)

visits_router = APIRouter(prefix="/visits", tags=["Visits & Calendar"])
techs_router = APIRouter(prefix="/technicians", tags=["Technicians"])
customers_router = APIRouter(prefix="/customers", tags=["Customers"])
waitlist_router = APIRouter(prefix="/waitlist", tags=["Smart Waitlist"])
reviews_router = APIRouter(prefix="/reviews", tags=["Human Review Queue"])


def _serialize_visit(v: Visit) -> dict:
    return {
        "id": v.id,
        "visit_code": v.visit_code,
        "customer_id": v.customer_id,
        "customer_name": v.customer.name if v.customer else None,
        "customer_phone": v.customer.phone if v.customer else None,
        "customer_zone": v.customer.zone if v.customer else None,
        "customer_language": v.customer.preferred_language if v.customer else "en",
        "dnd_enabled": v.customer.dnd_enabled if v.customer else False,
        "technician_id": v.technician_id,
        "technician_name": v.technician.name if v.technician else None,
        "technician_code": v.technician.tech_code if v.technician else None,
        "scheduled_date": v.scheduled_date.isoformat(),
        "slot_start": v.slot_start,
        "slot_end": v.slot_end,
        "appliance_type": v.appliance_type,
        "appliance_brand": v.appliance_brand,
        "appliance_problem": v.appliance_problem,
        "address_landmark": v.address_landmark,
        "status": v.status,
        "confirmation_status": v.confirmation_status,
        "priority": v.priority,
        "safety_hazard": v.safety_hazard,
        "source": v.source,
        "decision_reason": v.decision_reason,
        "updated_at": v.updated_at.isoformat() if v.updated_at else None,
    }


@visits_router.get("")
def list_visits(
    status: Optional[str] = None,
    scheduled_date: Optional[date] = None,
    db: Session = Depends(get_db),
):
    stmt = select(Visit).order_by(Visit.scheduled_date, Visit.slot_start, Visit.id)
    if status:
        stmt = stmt.where(Visit.status == status)
    if scheduled_date:
        stmt = stmt.where(Visit.scheduled_date == scheduled_date)
    visits = db.scalars(stmt).all()
    return {"items": [_serialize_visit(v) for v in visits]}


@visits_router.get("/calendar")
def get_calendar(target_date: Optional[date] = None, db: Session = Depends(get_db)):
    day = target_date or get_tomorrow()
    techs = db.scalars(select(Technician).where(Technician.is_active.is_(True)).order_by(Technician.tech_code)).all()
    visits = db.scalars(select(Visit).where(Visit.scheduled_date == day)).all()

    matrix = []
    for tech in techs:
        slots = []
        for s_start, s_end in TIME_SLOTS:
            matched = next(
                (
                    v
                    for v in visits
                    if v.technician_id == tech.id
                    and v.slot_start == s_start
                    and v.status in ("pending_confirmation", "confirmed", "rescheduled", "escalated_human")
                ),
                None,
            )
            slots.append(
                {
                    "slot_start": s_start,
                    "slot_end": s_end,
                    "visit": _serialize_visit(matched) if matched else None,
                }
            )
        matrix.append(
            {
                "technician_id": tech.id,
                "tech_code": tech.tech_code,
                "name": tech.name,
                "skills": tech.skills,
                "zones": tech.zones,
                "rating": tech.rating,
                "slots": slots,
            }
        )
    return {"date": day.isoformat(), "time_slots": TIME_SLOTS, "technicians": matrix}


@visits_router.post("", status_code=201)
def create_visit(payload: VisitCreateRequest, db: Session = Depends(get_db)):
    res = book_visit_atomic(
        db,
        customer_id=payload.customer_id,
        technician_id=payload.technician_id,
        scheduled_date=payload.scheduled_date,
        slot_start=payload.slot_start,
        appliance_type=payload.appliance_type,
        appliance_problem=payload.appliance_problem,
        priority=payload.priority,
        address_landmark=payload.address_landmark,
    )
    if not res.get("ok"):
        raise HTTPException(status_code=409, detail=res.get("error", "Slot conflict"))
    return res


@visits_router.post("/{visit_id}/confirm")
def api_confirm_visit(visit_id: int, db: Session = Depends(get_db)):
    res = confirm_visit(db, visit_id=visit_id, actor_email="operator")
    if not res.get("ok"):
        raise HTTPException(status_code=404, detail=res.get("error"))
    return res


@visits_router.post("/{visit_id}/reschedule")
def api_reschedule_visit(visit_id: int, payload: VisitRescheduleRequest, db: Session = Depends(get_db)):
    res = reschedule_visit_safely(
        db,
        visit_id=visit_id,
        new_slot_start=payload.new_slot_start,
        new_date=payload.new_date,
        actor_email="operator",
    )
    return res


@visits_router.post("/{visit_id}/cancel")
def api_cancel_visit(visit_id: int, payload: VisitCancelRequest, db: Session = Depends(get_db)):
    res = cancel_visit(
        db,
        visit_id=visit_id,
        reason_note=payload.reason,
        auto_promote_waitlist=payload.auto_promote_waitlist,
        actor_email="operator",
    )
    if not res.get("ok"):
        raise HTTPException(status_code=404, detail=res.get("error"))
    return res


@techs_router.get("")
def list_technicians(db: Session = Depends(get_db)):
    techs = db.scalars(select(Technician).order_by(Technician.tech_code)).all()
    tomorrow = get_tomorrow()
    out = []
    for t in techs:
        active = db.scalars(
            select(Visit).where(
                Visit.technician_id == t.id,
                Visit.scheduled_date == tomorrow,
                Visit.status.in_(("pending_confirmation", "confirmed", "rescheduled", "escalated_human")),
            )
        ).all()
        out.append(
            {
                "id": t.id,
                "tech_code": t.tech_code,
                "name": t.name,
                "phone": t.phone,
                "skills": t.skills,
                "zones": t.zones,
                "rating": t.rating,
                "max_daily_visits": t.max_daily_visits,
                "assigned_tomorrow": len(active),
                "utilization_pct": round((len(active) / max(1, t.max_daily_visits)) * 100, 1),
                "is_active": t.is_active,
            }
        )
    return {"items": out}


@techs_router.post("", status_code=201)
def create_technician(payload: TechnicianCreateRequest, db: Session = Depends(get_db)):
    tech = Technician(**payload.model_dump())
    db.add(tech)
    db.commit()
    db.refresh(tech)
    return {"id": tech.id, "tech_code": tech.tech_code, "name": tech.name}


@customers_router.get("")
def list_customers(dnd_only: bool = False, db: Session = Depends(get_db)):
    stmt = select(Customer).order_by(Customer.customer_code)
    if dnd_only:
        stmt = stmt.where(Customer.dnd_enabled.is_(True))
    items = db.scalars(stmt).all()
    return {
        "items": [
            {
                "id": c.id,
                "customer_code": c.customer_code,
                "name": c.name,
                "phone": c.phone,
                "preferred_language": c.preferred_language,
                "zone": c.zone,
                "address": c.address,
                "landmark": c.landmark,
                "dnd_enabled": c.dnd_enabled,
                "dnd_reason": c.dnd_reason,
                "visit_count": len(c.visits),
            }
            for c in items
        ]
    }


@customers_router.post("", status_code=201)
def create_customer(payload: CustomerCreateRequest, db: Session = Depends(get_db)):
    cust = Customer(
        customer_code=f"CUST-{uuid.uuid4().hex[:5].upper()}",
        **payload.model_dump(),
    )
    db.add(cust)
    db.commit()
    db.refresh(cust)
    return {"id": cust.id, "customer_code": cust.customer_code, "name": cust.name}


@customers_router.patch("/{customer_id}/dnd")
def update_customer_dnd(customer_id: int, payload: CustomerDndRequest, db: Session = Depends(get_db)):
    cust = db.get(Customer, customer_id)
    if not cust:
        raise HTTPException(status_code=404, detail="Customer not found")
    cust.dnd_enabled = payload.dnd_enabled
    cust.dnd_reason = payload.reason
    cust.dnd_updated_at = datetime.now(timezone.utc)
    db.add(
        AuditLog(
            actor_email="operator",
            actor_role="operator",
            action="CUSTOMER_DND_UPDATED",
            resource_type="customer",
            resource_id=cust.customer_code,
            details={"dnd_enabled": payload.dnd_enabled, "reason": payload.reason},
        )
    )
    db.commit()
    return {"id": cust.id, "customer_code": cust.customer_code, "dnd_enabled": cust.dnd_enabled}


@waitlist_router.get("")
def list_waitlist(db: Session = Depends(get_db)):
    entries = db.scalars(select(WaitingListEntry).order_by(WaitingListEntry.id)).all()
    return {
        "items": [
            {
                "id": e.id,
                "waitlist_code": e.waitlist_code,
                "customer_id": e.customer_id,
                "customer_name": e.customer.name if e.customer else None,
                "appliance_type": e.appliance_type,
                "appliance_brand": e.appliance_brand,
                "appliance_problem": e.appliance_problem,
                "zone": e.zone,
                "preferred_date": e.preferred_date.isoformat(),
                "preferred_slot_start": e.preferred_slot_start,
                "preferred_slot_end": e.preferred_slot_end,
                "priority": e.priority,
                "status": e.status,
                "promoted_visit_id": e.promoted_visit_id,
                "decision_reason": e.decision_reason,
            }
            for e in entries
        ]
    }


@waitlist_router.post("", status_code=201)
def create_waitlist_entry(payload: WaitlistCreateRequest, db: Session = Depends(get_db)):
    entry = WaitingListEntry(
        waitlist_code=f"WL-{uuid.uuid4().hex[:5].upper()}",
        customer_id=payload.customer_id,
        appliance_type=payload.appliance_type,
        appliance_problem=payload.appliance_problem,
        zone=payload.zone,
        preferred_date=payload.preferred_date,
        preferred_slot_start=payload.preferred_slot_start,
        preferred_slot_end=slot_end_for(payload.preferred_slot_start),
        priority=payload.priority,
        status="waiting",
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return {"id": entry.id, "waitlist_code": entry.waitlist_code}


@waitlist_router.post("/auto-promote")
def trigger_waitlist_promotion(
    slot_start: str = Query(default="08:00"),
    target_date: Optional[date] = None,
    db: Session = Depends(get_db),
):
    day = target_date or get_tomorrow()
    res = promote_waitlist_for_slot(db, target_date=day, slot_start=slot_start, actor_email="operator")
    if not res:
        return {"promoted": False, "message": f"No open compatible slot found at {day} {slot_start} for waiting-list entries."}
    return {"promoted": True, "result": res}


@reviews_router.get("")
def list_reviews(status: Optional[str] = None, db: Session = Depends(get_db)):
    stmt = select(HumanReviewItem).order_by(HumanReviewItem.created_at.desc())
    if status:
        stmt = stmt.where(HumanReviewItem.status == status)
    items = db.scalars(stmt).all()
    return {
        "items": [
            {
                "id": r.id,
                "ticket_code": r.ticket_code,
                "visit_id": r.visit_id,
                "customer_name": r.customer.name if r.customer else None,
                "call_session_id": r.call_session_id,
                "reason_code": r.reason_code,
                "severity": r.severity,
                "summary": r.summary,
                "recommended_action": r.recommended_action,
                "status": r.status,
                "assigned_to": r.assigned_to,
                "resolution_note": r.resolution_note,
                "resolved_at": r.resolved_at.isoformat() if r.resolved_at else None,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in items
        ]
    }


@reviews_router.patch("/{review_id}")
def update_review(review_id: int, payload: ReviewUpdateRequest, db: Session = Depends(get_db)):
    item = db.get(HumanReviewItem, review_id)
    if not item:
        raise HTTPException(status_code=404, detail="Review ticket not found")
    item.status = payload.status
    if payload.assigned_to is not None:
        item.assigned_to = payload.assigned_to
    if payload.resolution_note is not None:
        item.resolution_note = payload.resolution_note
    if payload.status in ("resolved", "dismissed"):
        item.resolved_at = datetime.now(timezone.utc)
    db.add(
        AuditLog(
            actor_email=payload.assigned_to or "operator",
            actor_role="operator",
            action="HUMAN_REVIEW_UPDATED",
            resource_type="human_review",
            resource_id=item.ticket_code,
            details={"status": payload.status, "note": payload.resolution_note},
        )
    )
    db.commit()
    return {"id": item.id, "ticket_code": item.ticket_code, "status": item.status}
