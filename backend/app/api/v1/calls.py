import asyncio
import json
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, Query, WebSocket, WebSocketDisconnect
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.graph import GRAPH_TOPOLOGY, run_call_workflow
from app.agents.nodes import IVR_PROMPT
from app.db.models import Customer, Visit
from app.db.mongo import get_call_transcript, list_call_transcripts
from app.db.postgres import get_db
from app.schemas.api import CallSimulateRequest

router = APIRouter(prefix="/calls", tags=["Voice AI Call Simulator & Agents"])


class ConnectionManager:
    def __init__(self) -> None:
        self.active: list[WebSocket] = []

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        self.active.append(ws)

    def disconnect(self, ws: WebSocket) -> None:
        if ws in self.active:
            self.active.remove(ws)

    async def broadcast(self, event: dict) -> None:
        dead = []
        data = json.dumps(event, default=str)
        for ws in list(self.active):
            try:
                await ws.send_text(data)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws)


ws_manager = ConnectionManager()


@router.get("/ivr-prompt")
def get_ivr_prompt():
    return {
        "prompt_en": IVR_PROMPT,
        "prompt_hi": "कल की रिपेयर विजिट कन्फर्म करने के लिए 1 दबाएं, कैंसल करने के लिए 2 दबाएं, और समय बदलने के लिए 3 दबाएं।",
        "options": [
            {"key": "1", "label": "Confirm visit"},
            {"key": "2", "label": "Cancel visit"},
            {"key": "3", "label": "Reschedule visit"},
            {"key": "7", "label": "Invalid key (demo Case 1)"},
            {"key": "no_answer", "label": "No answer (demo Case 2)"},
        ],
    }


@router.get("/topology")
def get_graph_topology():
    return GRAPH_TOPOLOGY


@router.post("/simulate")
async def simulate_call(payload: CallSimulateRequest, db: Session = Depends(get_db)):
    session_id = payload.call_session_id or f"call-{uuid.uuid4().hex[:10]}"
    visit: Optional[Visit] = None
    customer: Optional[Customer] = None

    if payload.visit_id:
        visit = db.get(Visit, payload.visit_id)
        if visit:
            customer = db.get(Customer, visit.customer_id)

    initial_state = {
        "call_session_id": session_id,
        "visit_id": None if payload.dry_run else (visit.id if visit else None),
        "visit_code": visit.visit_code if visit else "SIM-GUEST",
        "customer_id": None if payload.dry_run else (customer.id if customer else None),
        "customer_name": customer.name if customer else "Demo Customer",
        "customer_zone": customer.zone if customer else "Indiranagar",
        "customer_language": customer.preferred_language if customer else "en",
        "scheduled_date": visit.scheduled_date.isoformat() if visit else "tomorrow",
        "current_slot_start": visit.slot_start if visit else "08:00",
        "current_slot_end": visit.slot_end if visit else "10:00",
        "appliance_type": visit.appliance_type if visit else "ac",
        "previous_dtmf": payload.previous_dtmf,
        "dtmf_key": payload.dtmf_key,
        "user_message": payload.user_message,
        "conversation_history": payload.conversation_history,
        "retry_count": payload.retry_count,
        "dnd_already_enabled": bool(customer.dnd_enabled) if customer else False,
        "trace_steps": [],
    }

    result = run_call_workflow(db, initial_state, thread_id=session_id)

    response = {
        "call_session_id": session_id,
        "visit_code": initial_state["visit_code"],
        "customer_name": initial_state["customer_name"],
        "call_status": result.get("call_status"),
        "intent": result.get("intent"),
        "detected_language": result.get("detected_language"),
        "intent_confidence": result.get("intent_confidence"),
        "extracted_json": result.get("extracted", {}),
        "rag_result": result.get("rag_result"),
        "risk_level": result.get("risk_level"),
        "safety_hazard": result.get("safety_hazard", False),
        "requires_human": result.get("requires_human", False),
        "human_reason_code": result.get("human_reason_code"),
        "human_ticket_code": result.get("human_ticket_code"),
        "schedule_action": result.get("schedule_action"),
        "schedule_result": result.get("schedule_result"),
        "final_reply": result.get("final_reply"),
        "one_line_reason": result.get("one_line_reason"),
        "summary": result.get("summary"),
        "trace_steps": result.get("trace_steps", []),
        "conversation_history": result.get("conversation_history", []),
        "total_latency_ms": result.get("total_latency_ms", 0.0),
        "llm_mode": result.get("llm_mode", "offline"),
    }

    await ws_manager.broadcast({"type": "call_processed", "data": response})
    return response


@router.get("/transcripts")
def get_transcripts(
    limit: int = Query(default=40, ge=1, le=200),
    routed_to_human: Optional[bool] = None,
):
    return {"items": list_call_transcripts(limit=limit, routed_to_human=routed_to_human)}


@router.get("/transcripts/{call_session_id}")
def get_single_transcript(call_session_id: str):
    doc = get_call_transcript(call_session_id)
    if not doc:
        return {"found": False, "item": None}
    return {"found": True, "item": doc}


@router.websocket("/ws")
async def calls_websocket(ws: WebSocket):
    await ws_manager.connect(ws)
    try:
        await ws.send_text(json.dumps({"type": "connected", "message": "Live call & agent stream connected"}))
        while True:
            _ = await ws.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect(ws)
    except Exception:
        ws_manager.disconnect(ws)
