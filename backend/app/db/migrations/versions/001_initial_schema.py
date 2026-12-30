"""Initial schema for RepairConnect AI 2.0 with double-booking prevention.

Revision ID: 001_initial_schema
Revises:
Create Date: 2026-12-30
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("email", sa.String(255), nullable=False, unique=True),
        sa.Column("full_name", sa.String(150), nullable=False),
        sa.Column("role", sa.String(32), nullable=False, server_default="operator"),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "customers",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("customer_code", sa.String(32), nullable=False, unique=True),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("phone", sa.String(32), nullable=False),
        sa.Column("preferred_language", sa.String(16), nullable=False, server_default="en"),
        sa.Column("zone", sa.String(80), nullable=False),
        sa.Column("address", sa.Text(), nullable=False),
        sa.Column("landmark", sa.String(255), nullable=True),
        sa.Column("latitude", sa.Float(), nullable=False, server_default="12.9716"),
        sa.Column("longitude", sa.Float(), nullable=False, server_default="77.5946"),
        sa.Column("dnd_enabled", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("dnd_reason", sa.Text(), nullable=True),
        sa.Column("dnd_updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_customers_code", "customers", ["customer_code"], unique=True)
    op.create_index("ix_customers_phone", "customers", ["phone"])
    op.create_index("ix_customers_dnd_enabled", "customers", ["dnd_enabled"])

    op.create_table(
        "technicians",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("tech_code", sa.String(32), nullable=False, unique=True),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("phone", sa.String(32), nullable=False),
        sa.Column("skills", sa.JSON(), nullable=False),
        sa.Column("zones", sa.JSON(), nullable=False),
        sa.Column("home_lat", sa.Float(), nullable=False, server_default="12.9716"),
        sa.Column("home_lng", sa.Float(), nullable=False, server_default="77.5946"),
        sa.Column("work_start_slot", sa.String(5), nullable=False, server_default="08:00"),
        sa.Column("work_end_slot", sa.String(5), nullable=False, server_default="20:00"),
        sa.Column("rating", sa.Float(), nullable=False, server_default="4.7"),
        sa.Column("max_daily_visits", sa.Integer(), nullable=False, server_default="6"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_technicians_code", "technicians", ["tech_code"], unique=True)

    op.create_table(
        "visits",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("visit_code", sa.String(32), nullable=False, unique=True),
        sa.Column("customer_id", sa.Integer(), sa.ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("technician_id", sa.Integer(), sa.ForeignKey("technicians.id", ondelete="SET NULL"), nullable=True),
        sa.Column("scheduled_date", sa.Date(), nullable=False),
        sa.Column("slot_start", sa.String(5), nullable=False),
        sa.Column("slot_end", sa.String(5), nullable=False),
        sa.Column("appliance_type", sa.String(64), nullable=False),
        sa.Column("appliance_brand", sa.String(64), nullable=True),
        sa.Column("appliance_problem", sa.Text(), nullable=False),
        sa.Column("address_landmark", sa.String(255), nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default="pending_confirmation"),
        sa.Column("confirmation_status", sa.String(32), nullable=False, server_default="pending"),
        sa.Column("priority", sa.String(16), nullable=False, server_default="normal"),
        sa.Column("safety_hazard", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("source", sa.String(32), nullable=False, server_default="scheduled"),
        sa.Column("decision_reason", sa.Text(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_visits_code", "visits", ["visit_code"], unique=True)
    op.create_index("ix_visits_date_status", "visits", ["scheduled_date", "status"])
    # Partial unique index strictly blocks double-booking the same technician slot.
    op.execute(
        """
        CREATE UNIQUE INDEX uq_active_technician_slot
        ON visits (technician_id, scheduled_date, slot_start)
        WHERE technician_id IS NOT NULL
          AND status IN ('pending_confirmation', 'confirmed', 'rescheduled', 'escalated_human');
        """
    )

    op.create_table(
        "call_responses",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("visit_id", sa.Integer(), sa.ForeignKey("visits.id", ondelete="SET NULL"), nullable=True),
        sa.Column("customer_id", sa.Integer(), sa.ForeignKey("customers.id", ondelete="SET NULL"), nullable=True),
        sa.Column("call_session_id", sa.String(64), nullable=False),
        sa.Column("dtmf_key", sa.String(8), nullable=True),
        sa.Column("response_type", sa.String(32), nullable=False),
        sa.Column("raw_input", sa.Text(), nullable=False, server_default=""),
        sa.Column("detected_language", sa.String(16), nullable=False, server_default="en"),
        sa.Column("bot_reply", sa.Text(), nullable=False, server_default=""),
        sa.Column("routed_to_human", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("latency_ms", sa.Float(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_call_responses_session", "call_responses", ["call_session_id"])
    op.create_index("ix_call_responses_type", "call_responses", ["response_type"])

    op.create_table(
        "waiting_list",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("waitlist_code", sa.String(32), nullable=False, unique=True),
        sa.Column("customer_id", sa.Integer(), sa.ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("appliance_type", sa.String(64), nullable=False),
        sa.Column("appliance_brand", sa.String(64), nullable=True),
        sa.Column("appliance_problem", sa.Text(), nullable=False),
        sa.Column("address_landmark", sa.String(255), nullable=True),
        sa.Column("zone", sa.String(80), nullable=False),
        sa.Column("preferred_date", sa.Date(), nullable=False),
        sa.Column("preferred_slot_start", sa.String(5), nullable=False),
        sa.Column("preferred_slot_end", sa.String(5), nullable=False),
        sa.Column("priority", sa.String(16), nullable=False, server_default="normal"),
        sa.Column("status", sa.String(32), nullable=False, server_default="waiting"),
        sa.Column("promoted_visit_id", sa.Integer(), sa.ForeignKey("visits.id", ondelete="SET NULL"), nullable=True),
        sa.Column("decision_reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_waiting_list_status", "waiting_list", ["status"])

    op.create_table(
        "final_schedule",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("scheduled_date", sa.Date(), nullable=False),
        sa.Column("technician_id", sa.Integer(), sa.ForeignKey("technicians.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("visit_id", sa.Integer(), sa.ForeignKey("visits.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("customer_id", sa.Integer(), sa.ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("slot_start", sa.String(5), nullable=False),
        sa.Column("slot_end", sa.String(5), nullable=False),
        sa.Column("appliance_type", sa.String(64), nullable=False),
        sa.Column("address_landmark", sa.String(255), nullable=True),
        sa.Column("assignment_source", sa.String(32), nullable=False, server_default="initial"),
        sa.Column("allocation_score", sa.Float(), nullable=False, server_default="1.0"),
        sa.Column("one_line_reason", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("technician_id", "scheduled_date", "slot_start", name="uq_final_schedule_tech_slot"),
    )

    op.create_table(
        "human_review_queue",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("ticket_code", sa.String(32), nullable=False, unique=True),
        sa.Column("visit_id", sa.Integer(), sa.ForeignKey("visits.id", ondelete="SET NULL"), nullable=True),
        sa.Column("customer_id", sa.Integer(), sa.ForeignKey("customers.id", ondelete="SET NULL"), nullable=True),
        sa.Column("call_session_id", sa.String(64), nullable=True),
        sa.Column("reason_code", sa.String(64), nullable=False),
        sa.Column("severity", sa.String(16), nullable=False, server_default="medium"),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("recommended_action", sa.Text(), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="open"),
        sa.Column("assigned_to", sa.String(150), nullable=True),
        sa.Column("resolution_note", sa.Text(), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_human_review_status", "human_review_queue", ["status"])

    op.create_table(
        "outbox_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("event_type", sa.String(80), nullable=False),
        sa.Column("aggregate_type", sa.String(64), nullable=False),
        sa.Column("aggregate_id", sa.String(64), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(24), nullable=False, server_default="pending"),
        sa.Column("retries", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
    )

    op.create_table(
        "idempotency_keys",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("idempotency_key", sa.String(128), nullable=False, unique=True),
        sa.Column("endpoint", sa.String(200), nullable=False),
        sa.Column("request_hash", sa.String(64), nullable=False),
        sa.Column("response_status", sa.Integer(), nullable=False),
        sa.Column("response_body", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("actor_email", sa.String(255), nullable=False, server_default="system"),
        sa.Column("actor_role", sa.String(32), nullable=False, server_default="system"),
        sa.Column("action", sa.String(100), nullable=False),
        sa.Column("resource_type", sa.String(64), nullable=False),
        sa.Column("resource_id", sa.String(64), nullable=False),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.Column("correlation_id", sa.String(64), nullable=False, server_default="-"),
        sa.Column("ip_address", sa.String(64), nullable=False, server_default="-"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_audit_logs_created_at", "audit_logs", ["created_at"])


def downgrade() -> None:
    op.drop_table("audit_logs")
    op.drop_table("idempotency_keys")
    op.drop_table("outbox_events")
    op.drop_table("human_review_queue")
    op.drop_table("final_schedule")
    op.drop_table("waiting_list")
    op.drop_table("call_responses")
    op.execute("DROP INDEX IF EXISTS uq_active_technician_slot;")
    op.drop_table("visits")
    op.drop_table("technicians")
    op.drop_table("customers")
    op.drop_table("users")
