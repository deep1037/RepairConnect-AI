import hashlib
import json
from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import verify_webhook_signature
from app.db.models import AuditLog, IdempotencyKey, OutboxEvent, Visit
from app.db.mongo import list_agent_decision_logs, list_call_transcripts
from app.db.postgres import get_db

audit_router = APIRouter(prefix="/audit", tags=["Audit Logs, Outbox & MongoDB"])
webhook_router = APIRouter(prefix="/webhooks", tags=["Signed Webhooks"])


@audit_router.get("/logs")
def get_audit_logs(
    limit: int = Query(default=60, ge=1, le=200),
    action: Optional[str] = None,
    db: Session = Depends(get_db),
):
    stmt = select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit)
    if action:
        stmt = stmt.where(AuditLog.action == action)
    rows = db.scalars(stmt).all()
    return {
        "items": [
            {
                "id": r.id,
                "actor_email": r.actor_email,
                "actor_role": r.actor_role,
                "action": r.action,
                "resource_type": r.resource_type,
                "resource_id": r.resource_id,
                "details": r.details,
                "correlation_id": r.correlation_id,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rows
        ]
    }


@audit_router.get("/outbox")
def get_outbox_events(limit: int = Query(default=40, ge=1, le=200), db: Session = Depends(get_db)):
    rows = db.scalars(select(OutboxEvent).order_by(OutboxEvent.created_at.desc()).limit(limit)).all()
    return {
        "items": [
            {
                "id": r.id,
                "event_type": r.event_type,
                "aggregate_type": r.aggregate_type,
                "aggregate_id": r.aggregate_id,
                "payload": r.payload,
                "status": r.status,
                "retries": r.retries,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rows
        ]
    }


@audit_router.get("/mongo-human-cases")
def get_mongo_human_cases(limit: int = Query(default=30, ge=1, le=100)):
    """Executes the required assignment MongoDB query finding cases sent to a human."""
    transcripts = list_call_transcripts(limit=limit, routed_to_human=True)
    decision_logs = list_agent_decision_logs(routed_to_human=True, limit=limit)
    return {
        "query": 'db.call_transcripts.find({ "routed_to_human": true }).sort({ "updated_at": -1 })',
        "transcript_count": len(transcripts),
        "transcripts": transcripts,
        "decision_logs": decision_logs,
    }


@webhook_router.post("/telephony")
async def telephony_webhook(
    request: Request,
    db: Session = Depends(get_db),
    x_signature_256: str = Header(default="", alias="X-Signature-256"),
    idempotency_key: str = Header(default="", alias="Idempotency-Key"),
):
    """Receives HMAC-SHA256 signed telephony provider webhooks with idempotency protection."""
    raw_body = await request.body()
    if not verify_webhook_signature(raw_body, x_signature_256):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid HMAC-SHA256 webhook signature",
        )

    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON payload")

    req_hash = hashlib.sha256(raw_body).hexdigest()
    if idempotency_key:
        existing = db.scalar(
            select(IdempotencyKey).where(IdempotencyKey.idempotency_key == idempotency_key)
        )
        if existing:
            return {**existing.response_body, "idempotent_replay": True}

    visit_code = payload.get("visit_code")
    visit = db.scalar(select(Visit).where(Visit.visit_code == visit_code)) if visit_code else None
    result_body = {
        "accepted": True,
        "event_id": payload.get("event_id"),
        "visit_code": visit_code,
        "visit_found": visit is not None,
        "idempotent_replay": False,
    }

    if idempotency_key:
        db.add(
            IdempotencyKey(
                idempotency_key=idempotency_key,
                endpoint="/api/v1/webhooks/telephony",
                request_hash=req_hash,
                response_status=200,
                response_body=result_body,
            )
        )

    db.add(
        AuditLog(
            actor_email="telephony-webhook",
            actor_role="system",
            action="WEBHOOK_RECEIVED",
            resource_type="webhook",
            resource_id=str(payload.get("event_id") or "unknown"),
            details={"visit_code": visit_code, "verified_hmac": True},
        )
    )
    db.commit()
    return result_body
