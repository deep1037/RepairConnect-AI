"""Deterministic, transactional technician scheduling engine.

Enforces strict business rules and PostgreSQL constraints — never allows an LLM
unrestricted database write access. Guarantees:
- Zero double-booking via row-level locking (`SELECT ... FOR UPDATE`) + partial unique index.
- Original appointment preservation when a requested alternative slot is occupied.
- Smart allocation scored by skill match, zone coverage, Haversine distance, workload, and rating.
- Automatic waiting-list promotion when a slot is freed by cancellation.
- Explainable one-line reason for every decision + transactional Outbox & Audit rows.
"""

import math
import uuid
from datetime import date, datetime, timezone
from typing import Any, Optional

from sqlalchemy import and_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models import (
    AuditLog,
    Customer,
    FinalSchedule,
    OutboxEvent,
    Technician,
    Visit,
    WaitingListEntry,
)

TIME_SLOTS: list[tuple[str, str]] = [
    ("08:00", "10:00"),
    ("10:00", "12:00"),
    ("12:00", "14:00"),
    ("14:00", "16:00"),
    ("16:00", "18:00"),
    ("18:00", "20:00"),
]

ACTIVE_VISIT_STATUSES = (
    "pending_confirmation",
    "confirmed",
    "rescheduled",
    "escalated_human",
)

PRIORITY_WEIGHT = {"emergency": 4, "high": 3, "normal": 2, "low": 1}


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lng2 - lng1)
    a = (
        math.sin(dphi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    )
    return 2.0 * r * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


def slot_end_for(slot_start: str) -> str:
    for start, end in TIME_SLOTS:
        if start == slot_start:
            return end
    try:
        h = int(slot_start.split(":")[0])
        return f"{min(20, h + 2):02d}:00"
    except Exception:
        return "12:00"


def _occupied_tech_ids_for_slot(
    db: Session,
    target_date: date,
    slot_start: str,
    exclude_visit_id: Optional[int] = None,
) -> set[int]:
    stmt = select(Visit.technician_id).where(
        and_(
            Visit.scheduled_date == target_date,
            Visit.slot_start == slot_start,
            Visit.technician_id.is_not(None),
            Visit.status.in_(ACTIVE_VISIT_STATUSES),
        )
    )
    if exclude_visit_id is not None:
        stmt = stmt.where(Visit.id != exclude_visit_id)
    return {tid for tid in db.scalars(stmt).all() if tid is not None}


def _daily_counts_by_tech(db: Session, target_date: date) -> dict[int, int]:
    stmt = select(Visit.technician_id).where(
        and_(
            Visit.scheduled_date == target_date,
            Visit.technician_id.is_not(None),
            Visit.status.in_(ACTIVE_VISIT_STATUSES),
        )
    )
    counts: dict[int, int] = {}
    for tid in db.scalars(stmt).all():
        if tid is not None:
            counts[tid] = counts.get(tid, 0) + 1
    return counts


def find_best_technician(
    db: Session,
    target_date: date,
    slot_start: str,
    appliance_type: str,
    zone: str,
    cust_lat: float,
    cust_lng: float,
    preferred_tech_id: Optional[int] = None,
    exclude_visit_id: Optional[int] = None,
) -> Optional[dict[str, Any]]:
    """Scores eligible available technicians deterministically and returns the best match."""
    techs = db.scalars(
        select(Technician).where(Technician.is_active.is_(True)).order_by(Technician.id)
    ).all()
    occupied = _occupied_tech_ids_for_slot(db, target_date, slot_start, exclude_visit_id)
    counts = _daily_counts_by_tech(db, target_date)

    candidates: list[dict[str, Any]] = []
    for tech in techs:
        if tech.id in occupied:
            continue
        if counts.get(tech.id, 0) >= tech.max_daily_visits:
            continue
        if slot_start < tech.work_start_slot or slot_start >= tech.work_end_slot:
            continue
        skills_lower = [s.lower() for s in (tech.skills or [])]
        if appliance_type and appliance_type.lower() not in skills_lower:
            continue

        dist = haversine_km(tech.home_lat, tech.home_lng, cust_lat, cust_lng)
        zone_match = 1.0 if zone in (tech.zones or []) else 0.0
        load_factor = max(0.0, 1.0 - (counts.get(tech.id, 0) / max(1, tech.max_daily_visits)))
        dist_score = max(0.0, 1.0 - (dist / 25.0))
        rating_score = min(1.0, (tech.rating or 4.5) / 5.0)
        continuity_bonus = 0.08 if (preferred_tech_id and tech.id == preferred_tech_id) else 0.0

        score = round(
            0.35 * zone_match
            + 0.25 * dist_score
            + 0.20 * load_factor
            + 0.12 * rating_score
            + continuity_bonus,
            3,
        )
        candidates.append(
            {
                "technician": tech,
                "score": score,
                "distance_km": round(dist, 2),
                "zone_match": bool(zone_match),
                "current_load": counts.get(tech.id, 0),
            }
        )

    if not candidates:
        return None
    candidates.sort(key=lambda c: (-c["score"], c["distance_km"], c["technician"].id))
    return candidates[0]


def get_alternative_open_slots(
    db: Session,
    target_date: date,
    appliance_type: str,
    zone: str,
    cust_lat: float,
    cust_lng: float,
    exclude_slot: str,
) -> list[dict[str, Any]]:
    alternatives: list[dict[str, Any]] = []
    for start, end in TIME_SLOTS:
        if start == exclude_slot:
            continue
        best = find_best_technician(
            db, target_date, start, appliance_type, zone, cust_lat, cust_lng
        )
        if best:
            tech = best["technician"]
            alternatives.append(
                {
                    "slot_start": start,
                    "slot_end": end,
                    "technician_id": tech.id,
                    "technician_name": tech.name,
                    "score": best["score"],
                }
            )
    return alternatives[:3]


def _sync_final_schedule_for_visit(
    db: Session, visit: Visit, assignment_source: str, score: float, reason: str
) -> None:
    existing = db.scalar(select(FinalSchedule).where(FinalSchedule.visit_id == visit.id))
    if visit.status in ("cancelled", "dnd_suppressed") or visit.technician_id is None:
        if existing:
            db.delete(existing)
        return
    if existing:
        existing.scheduled_date = visit.scheduled_date
        existing.technician_id = visit.technician_id
        existing.slot_start = visit.slot_start
        existing.slot_end = visit.slot_end
        existing.appliance_type = visit.appliance_type
        existing.address_landmark = visit.address_landmark
        existing.assignment_source = assignment_source
        existing.allocation_score = score
        existing.one_line_reason = reason
    else:
        db.add(
            FinalSchedule(
                scheduled_date=visit.scheduled_date,
                technician_id=visit.technician_id,
                visit_id=visit.id,
                customer_id=visit.customer_id,
                slot_start=visit.slot_start,
                slot_end=visit.slot_end,
                appliance_type=visit.appliance_type,
                address_landmark=visit.address_landmark,
                assignment_source=assignment_source,
                allocation_score=score,
                one_line_reason=reason,
            )
        )


def _emit_outbox(db: Session, event_type: str, aggregate_type: str, aggregate_id: str, payload: dict[str, Any]) -> None:
    db.add(
        OutboxEvent(
            event_type=event_type,
            aggregate_type=aggregate_type,
            aggregate_id=aggregate_id,
            payload=payload,
            status="pending",
        )
    )


def _write_audit(db: Session, action: str, resource_type: str, resource_id: str, details: dict[str, Any], actor_email: str = "scheduling-agent") -> None:
    db.add(
        AuditLog(
            actor_email=actor_email,
            actor_role="agent" if actor_email.endswith("agent") else "operator",
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            details=details,
        )
    )


def confirm_visit(
    db: Session,
    visit_id: int,
    appliance_problem: Optional[str] = None,
    address_landmark: Optional[str] = None,
    actor_email: str = "scheduling-agent",
) -> dict[str, Any]:
    visit = db.scalar(select(Visit).where(Visit.id == visit_id).with_for_update())
    if not visit:
        return {"ok": False, "error": "Visit not found"}

    if appliance_problem:
        visit.appliance_problem = appliance_problem
    if address_landmark:
        visit.address_landmark = address_landmark

    visit.status = "confirmed"
    visit.confirmation_status = "confirmed"
    visit.version += 1
    tech_name = visit.technician.name if visit.technician else "unassigned technician"
    reason = f"Confirmed by customer for {visit.scheduled_date} {visit.slot_start}-{visit.slot_end} with {tech_name}."
    visit.decision_reason = reason

    _sync_final_schedule_for_visit(db, visit, "initial", 0.96, reason)
    _emit_outbox(db, "visit.confirmed", "visit", visit.visit_code, {"visit_code": visit.visit_code, "slot": f"{visit.slot_start}-{visit.slot_end}"})
    _write_audit(db, "VISIT_CONFIRMED", "visit", visit.visit_code, {"reason": reason}, actor_email)
    db.commit()
    db.refresh(visit)
    return {"ok": True, "visit_code": visit.visit_code, "status": visit.status, "reason": reason}


def reschedule_visit_safely(
    db: Session,
    visit_id: int,
    new_slot_start: str,
    new_date: Optional[date] = None,
    appliance_problem: Optional[str] = None,
    address_landmark: Optional[str] = None,
    actor_email: str = "scheduling-agent",
) -> dict[str, Any]:
    """Moves a visit to the requested slot ONLY if a qualified technician is free.

    Otherwise PRESERVES the original appointment intact and returns alternatives!
    """
    visit = db.scalar(select(Visit).where(Visit.id == visit_id).with_for_update())
    if not visit:
        return {"ok": False, "error": "Visit not found", "preserved_original": False}

    target_date = new_date or visit.scheduled_date
    original_slot = f"{visit.slot_start}-{visit.slot_end}"
    customer = db.get(Customer, visit.customer_id)

    best = find_best_technician(
        db=db,
        target_date=target_date,
        slot_start=new_slot_start,
        appliance_type=visit.appliance_type,
        zone=customer.zone if customer else "",
        cust_lat=customer.latitude if customer else 12.9716,
        cust_lng=customer.longitude if customer else 77.5946,
        preferred_tech_id=visit.technician_id,
        exclude_visit_id=visit.id,
    )

    if not best:
        alternatives = get_alternative_open_slots(
            db,
            target_date,
            visit.appliance_type,
            customer.zone if customer else "",
            customer.latitude if customer else 12.9716,
            customer.longitude if customer else 77.5946,
            exclude_slot=new_slot_start,
        )
        reason = (
            f"Requested slot {target_date} {new_slot_start}-{slot_end_for(new_slot_start)} is already full; "
            f"original appointment {original_slot} preserved."
        )
        visit.decision_reason = reason
        _write_audit(
            db,
            "RESCHEDULE_SLOT_FULL_PRESERVED",
            "visit",
            visit.visit_code,
            {"requested_slot": new_slot_start, "preserved_slot": original_slot, "alternatives": alternatives},
            actor_email,
        )
        db.commit()
        return {
            "ok": False,
            "slot_full": True,
            "preserved_original": True,
            "original_slot": original_slot,
            "requested_slot": f"{new_slot_start}-{slot_end_for(new_slot_start)}",
            "alternatives": alternatives,
            "reason": reason,
        }

    # Check if old slot was freed so we can promote waitlist later
    old_date = visit.scheduled_date
    old_slot_start = visit.slot_start
    old_tech_id = visit.technician_id

    chosen_tech: Technician = best["technician"]
    visit.scheduled_date = target_date
    visit.slot_start = new_slot_start
    visit.slot_end = slot_end_for(new_slot_start)
    visit.technician_id = chosen_tech.id
    if appliance_problem:
        visit.appliance_problem = appliance_problem
    if address_landmark:
        visit.address_landmark = address_landmark
    visit.status = "rescheduled"
    visit.confirmation_status = "rescheduled"
    visit.version += 1

    reason = (
        f"Rescheduled from {original_slot} to {new_slot_start}-{visit.slot_end} "
        f"with {chosen_tech.name} (score {best['score']}, {best['distance_km']} km)."
    )
    visit.decision_reason = reason
    _sync_final_schedule_for_visit(db, visit, "rescheduled", best["score"], reason)
    _emit_outbox(
        db,
        "visit.rescheduled",
        "visit",
        visit.visit_code,
        {"old_slot": original_slot, "new_slot": f"{visit.slot_start}-{visit.slot_end}", "technician": chosen_tech.tech_code},
    )
    _write_audit(db, "VISIT_RESCHEDULED", "visit", visit.visit_code, {"reason": reason}, actor_email)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        return {
            "ok": False,
            "slot_full": True,
            "preserved_original": True,
            "original_slot": original_slot,
            "reason": f"Concurrent booking conflict detected on {new_slot_start}; original slot {original_slot} preserved.",
            "alternatives": [],
        }

    promoted = None
    if old_tech_id is not None and (old_date != target_date or old_slot_start != new_slot_start):
        promoted = promote_waitlist_for_slot(db, old_date, old_slot_start, old_tech_id)

    return {
        "ok": True,
        "visit_code": visit.visit_code,
        "status": visit.status,
        "new_slot": f"{visit.slot_start}-{visit.slot_end}",
        "technician_name": chosen_tech.name,
        "allocation_score": best["score"],
        "reason": reason,
        "promoted_waitlist": promoted,
    }


def promote_waitlist_for_slot(
    db: Session,
    target_date: date,
    slot_start: str,
    technician_id: Optional[int] = None,
    actor_email: str = "scheduling-agent",
) -> Optional[dict[str, Any]]:
    """Deterministically fills a freed slot from compatible waiting-list entries."""
    entries = db.scalars(
        select(WaitingListEntry)
        .where(
            and_(
                WaitingListEntry.status == "waiting",
                WaitingListEntry.preferred_date == target_date,
            )
        )
        .order_by(WaitingListEntry.created_at)
        .with_for_update()
    ).all()

    if not entries:
        return None

    # Sort by priority descending, exact slot match, then FIFO created_at
    ranked = sorted(
        entries,
        key=lambda e: (
            -PRIORITY_WEIGHT.get(e.priority, 1),
            0 if e.preferred_slot_start == slot_start else 1,
            e.created_at,
        ),
    )

    for entry in ranked:
        customer = db.get(Customer, entry.customer_id)
        if not customer or customer.dnd_enabled:
            continue
        best = find_best_technician(
            db,
            target_date,
            slot_start,
            entry.appliance_type,
            entry.zone,
            customer.latitude,
            customer.longitude,
            preferred_tech_id=technician_id,
        )
        if not best:
            continue
        tech: Technician = best["technician"]
        code = f"VIS-W{uuid.uuid4().hex[:5].upper()}"
        reason = (
            f"Auto-promoted from waitlist {entry.waitlist_code} ({entry.priority} priority) "
            f"into freed {slot_start}-{slot_end_for(slot_start)} slot with {tech.name} "
            f"(score {best['score']}, skill match: {entry.appliance_type})."
        )
        new_visit = Visit(
            visit_code=code,
            customer_id=customer.id,
            technician_id=tech.id,
            scheduled_date=target_date,
            slot_start=slot_start,
            slot_end=slot_end_for(slot_start),
            appliance_type=entry.appliance_type,
            appliance_brand=entry.appliance_brand,
            appliance_problem=entry.appliance_problem,
            address_landmark=entry.address_landmark or customer.landmark,
            status="confirmed",
            confirmation_status="confirmed",
            priority=entry.priority,
            source="waitlist_promoted",
            decision_reason=reason,
        )
        db.add(new_visit)
        try:
            db.flush()
            entry.status = "promoted"
            entry.promoted_visit_id = new_visit.id
            entry.decision_reason = reason
            _sync_final_schedule_for_visit(db, new_visit, "waitlist_promoted", best["score"], reason)
            _emit_outbox(
                db,
                "waitlist.promoted",
                "waiting_list",
                entry.waitlist_code,
                {"visit_code": code, "technician": tech.tech_code, "slot": slot_start},
            )
            _write_audit(db, "WAITLIST_PROMOTED", "waiting_list", entry.waitlist_code, {"visit_code": code, "reason": reason}, actor_email)
            db.commit()
            return {
                "waitlist_code": entry.waitlist_code,
                "promoted_visit_code": code,
                "customer_name": customer.name,
                "technician_name": tech.name,
                "slot": f"{slot_start}-{slot_end_for(slot_start)}",
                "reason": reason,
            }
        except IntegrityError:
            db.rollback()
            continue
    return None


def cancel_visit(
    db: Session,
    visit_id: int,
    reason_note: str = "Cancelled by customer",
    auto_promote_waitlist: bool = True,
    actor_email: str = "scheduling-agent",
) -> dict[str, Any]:
    visit = db.scalar(select(Visit).where(Visit.id == visit_id).with_for_update())
    if not visit:
        return {"ok": False, "error": "Visit not found"}

    freed_date = visit.scheduled_date
    freed_slot = visit.slot_start
    freed_tech_id = visit.technician_id
    visit.status = "cancelled"
    visit.confirmation_status = "cancelled"
    visit.version += 1
    visit.decision_reason = f"Cancelled: {reason_note}. Freed slot {freed_slot}-{visit.slot_end} released."

    _sync_final_schedule_for_visit(db, visit, "initial", 0.0, visit.decision_reason)
    _emit_outbox(
        db,
        "visit.cancelled",
        "visit",
        visit.visit_code,
        {"freed_slot": freed_slot, "freed_date": freed_date.isoformat(), "reason": reason_note},
    )
    _write_audit(db, "VISIT_CANCELLED", "visit", visit.visit_code, {"reason": reason_note}, actor_email)
    db.commit()

    promoted = None
    if auto_promote_waitlist and freed_tech_id is not None:
        promoted = promote_waitlist_for_slot(db, freed_date, freed_slot, freed_tech_id, actor_email)

    return {
        "ok": True,
        "visit_code": visit.visit_code,
        "status": "cancelled",
        "freed_slot": f"{freed_slot}-{visit.slot_end}",
        "reason": visit.decision_reason,
        "promoted_waitlist": promoted,
    }


def book_visit_atomic(
    db: Session,
    customer_id: int,
    technician_id: int,
    scheduled_date: date,
    slot_start: str,
    appliance_type: str,
    appliance_problem: str,
    priority: str = "normal",
    address_landmark: Optional[str] = None,
    actor_email: str = "operator",
) -> dict[str, Any]:
    """Atomic booking helper used by API & concurrency tests to verify zero double-booking."""
    visit_code = f"VIS-{uuid.uuid4().hex[:6].upper()}"
    slot_end = slot_end_for(slot_start)
    visit = Visit(
        visit_code=visit_code,
        customer_id=customer_id,
        technician_id=technician_id,
        scheduled_date=scheduled_date,
        slot_start=slot_start,
        slot_end=slot_end,
        appliance_type=appliance_type,
        appliance_problem=appliance_problem,
        address_landmark=address_landmark,
        status="confirmed",
        confirmation_status="confirmed",
        priority=priority,
        source="manual",
        decision_reason=f"Booked atomically for technician ID {technician_id} at {slot_start}-{slot_end}.",
    )
    db.add(visit)
    try:
        db.flush()
        _sync_final_schedule_for_visit(db, visit, "initial", 1.0, visit.decision_reason)
        _write_audit(db, "VISIT_BOOKED", "visit", visit_code, {"technician_id": technician_id, "slot": slot_start}, actor_email)
        db.commit()
        db.refresh(visit)
        return {"ok": True, "visit_id": visit.id, "visit_code": visit_code, "slot": f"{slot_start}-{slot_end}"}
    except IntegrityError:
        db.rollback()
        return {
            "ok": False,
            "conflict": True,
            "error": f"Slot {scheduled_date} {slot_start} is already booked for technician ID {technician_id}.",
        }
