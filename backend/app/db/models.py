from datetime import date, datetime, timezone
from typing import Any, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.postgres import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False, default="operator")
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Customer(Base):
    __tablename__ = "customers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    customer_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    phone: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    preferred_language: Mapped[str] = mapped_column(String(16), default="en", nullable=False)
    zone: Mapped[str] = mapped_column(String(80), nullable=False)
    address: Mapped[str] = mapped_column(Text, nullable=False)
    landmark: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    latitude: Mapped[float] = mapped_column(Float, default=12.9716, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, default=77.5946, nullable=False)
    dnd_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    dnd_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    dnd_updated_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    visits: Mapped[list["Visit"]] = relationship(back_populates="customer")


class Technician(Base):
    __tablename__ = "technicians"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    tech_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    phone: Mapped[str] = mapped_column(String(32), nullable=False)
    skills: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    zones: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    home_lat: Mapped[float] = mapped_column(Float, default=12.9716, nullable=False)
    home_lng: Mapped[float] = mapped_column(Float, default=77.5946, nullable=False)
    work_start_slot: Mapped[str] = mapped_column(String(5), default="08:00", nullable=False)
    work_end_slot: Mapped[str] = mapped_column(String(5), default="20:00", nullable=False)
    rating: Mapped[float] = mapped_column(Float, default=4.7, nullable=False)
    max_daily_visits: Mapped[int] = mapped_column(Integer, default=6, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    visits: Mapped[list["Visit"]] = relationship(back_populates="technician")


class Visit(Base):
    __tablename__ = "visits"
    __table_args__ = (
        # Guarantees the same technician slot cannot be booked twice for active visits.
        Index(
            "uq_active_technician_slot",
            "technician_id",
            "scheduled_date",
            "slot_start",
            unique=True,
            postgresql_where=text(
                "technician_id IS NOT NULL AND status IN ('pending_confirmation', 'confirmed', 'rescheduled', 'escalated_human')"
            ),
        ),
        Index("ix_visits_date_status", "scheduled_date", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    visit_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False)
    technician_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("technicians.id", ondelete="SET NULL"), nullable=True
    )
    scheduled_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    slot_start: Mapped[str] = mapped_column(String(5), nullable=False)  # e.g. "10:00"
    slot_end: Mapped[str] = mapped_column(String(5), nullable=False)    # e.g. "12:00"
    appliance_type: Mapped[str] = mapped_column(String(64), nullable=False)
    appliance_brand: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    appliance_problem: Mapped[str] = mapped_column(Text, nullable=False)
    address_landmark: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="pending_confirmation", index=True
    )
    confirmation_status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    priority: Mapped[str] = mapped_column(String(16), nullable=False, default="normal")
    safety_hazard: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    source: Mapped[str] = mapped_column(String(32), nullable=False, default="scheduled")
    decision_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    customer: Mapped["Customer"] = relationship(back_populates="visits")
    technician: Mapped[Optional["Technician"]] = relationship(back_populates="visits")
    call_responses: Mapped[list["CallResponse"]] = relationship(
        back_populates="visit", cascade="all, delete-orphan"
    )


class CallResponse(Base):
    __tablename__ = "call_responses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    visit_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("visits.id", ondelete="SET NULL"), nullable=True, index=True
    )
    customer_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("customers.id", ondelete="SET NULL"), nullable=True, index=True
    )
    call_session_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    dtmf_key: Mapped[Optional[str]] = mapped_column(String(8), nullable=True)
    response_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    raw_input: Mapped[str] = mapped_column(Text, nullable=False, default="")
    detected_language: Mapped[str] = mapped_column(String(16), default="en", nullable=False)
    bot_reply: Mapped[str] = mapped_column(Text, nullable=False, default="")
    routed_to_human: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    latency_ms: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    visit: Mapped[Optional["Visit"]] = relationship(back_populates="call_responses")


class WaitingListEntry(Base):
    __tablename__ = "waiting_list"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    waitlist_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False)
    appliance_type: Mapped[str] = mapped_column(String(64), nullable=False)
    appliance_brand: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    appliance_problem: Mapped[str] = mapped_column(Text, nullable=False)
    address_landmark: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    zone: Mapped[str] = mapped_column(String(80), nullable=False)
    preferred_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    preferred_slot_start: Mapped[str] = mapped_column(String(5), nullable=False)
    preferred_slot_end: Mapped[str] = mapped_column(String(5), nullable=False)
    priority: Mapped[str] = mapped_column(String(16), default="normal", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="waiting", nullable=False, index=True)
    promoted_visit_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("visits.id", ondelete="SET NULL"), nullable=True
    )
    decision_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    customer: Mapped["Customer"] = relationship()


class FinalSchedule(Base):
    __tablename__ = "final_schedule"
    __table_args__ = (
        UniqueConstraint(
            "technician_id", "scheduled_date", "slot_start", name="uq_final_schedule_tech_slot"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    scheduled_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    technician_id: Mapped[int] = mapped_column(
        ForeignKey("technicians.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    visit_id: Mapped[int] = mapped_column(
        ForeignKey("visits.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    customer_id: Mapped[int] = mapped_column(
        ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False
    )
    slot_start: Mapped[str] = mapped_column(String(5), nullable=False)
    slot_end: Mapped[str] = mapped_column(String(5), nullable=False)
    appliance_type: Mapped[str] = mapped_column(String(64), nullable=False)
    address_landmark: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    assignment_source: Mapped[str] = mapped_column(String(32), default="initial", nullable=False)
    allocation_score: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    one_line_reason: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    technician: Mapped["Technician"] = relationship()
    visit: Mapped["Visit"] = relationship()
    customer: Mapped["Customer"] = relationship()


class HumanReviewItem(Base):
    __tablename__ = "human_review_queue"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    ticket_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    visit_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("visits.id", ondelete="SET NULL"), nullable=True
    )
    customer_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("customers.id", ondelete="SET NULL"), nullable=True
    )
    call_session_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    reason_code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, default="medium")
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    recommended_action: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="open", index=True)
    assigned_to: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    resolution_note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    visit: Mapped[Optional["Visit"]] = relationship()
    customer: Mapped[Optional["Customer"]] = relationship()


class OutboxEvent(Base):
    __tablename__ = "outbox_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    event_type: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    aggregate_type: Mapped[str] = mapped_column(String(64), nullable=False)
    aggregate_id: Mapped[str] = mapped_column(String(64), nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(24), default="pending", nullable=False, index=True)
    retries: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    processed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class IdempotencyKey(Base):
    __tablename__ = "idempotency_keys"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    endpoint: Mapped[str] = mapped_column(String(200), nullable=False)
    request_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    response_status: Mapped[int] = mapped_column(Integer, nullable=False)
    response_body: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    actor_email: Mapped[str] = mapped_column(String(255), nullable=False, default="system")
    actor_role: Mapped[str] = mapped_column(String(32), nullable=False, default="system")
    action: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    resource_type: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_id: Mapped[str] = mapped_column(String(64), nullable=False)
    details: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    correlation_id: Mapped[str] = mapped_column(String(64), nullable=False, default="-")
    ip_address: Mapped[str] = mapped_column(String(64), nullable=False, default="-")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
