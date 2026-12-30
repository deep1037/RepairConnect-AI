"""Production-shaped HTTP boundary over the existing deterministic agent workflow.

The API intentionally delegates business decisions to RepairService/LangGraph. It
never lets a client or an LLM write schedule rows directly.
"""
from __future__ import annotations

import os
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from repairconnect.config import Settings
from repairconnect.rag import answer_question
from repairconnect.scenarios import CASES
from repairconnect.service import RepairService


class CallRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    visit_id: str = Field(min_length=1, max_length=40)
    key: str = Field(default="", max_length=100)
    reply: str = Field(default="", max_length=2000)
    run_id: str | None = Field(default=None, max_length=100)


class KnowledgeRequest(BaseModel):
    question: str = Field(min_length=1, max_length=500)
    language: str = Field(default="en", pattern="^(en|hi)$")


class ConnectionManager:
    def __init__(self) -> None:
        self.active: set[WebSocket] = set()

    async def connect(self, socket: WebSocket) -> None:
        await socket.accept()
        self.active.add(socket)

    def disconnect(self, socket: WebSocket) -> None:
        self.active.discard(socket)

    async def broadcast(self, message: dict[str, Any]) -> None:
        for socket in tuple(self.active):
            try:
                await socket.send_json(message)
            except Exception:
                self.disconnect(socket)


class RateLimiter:
    def __init__(self, limit: int = 60, window: int = 60) -> None:
        self.limit, self.window = limit, window
        self.events: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, identity: str) -> bool:
        now = time.monotonic()
        bucket = self.events[identity]
        while bucket and now - bucket[0] > self.window:
            bucket.popleft()
        if len(bucket) >= self.limit:
            return False
        bucket.append(now)
        return True


settings = Settings.from_env()
service = RepairService(settings)
limiter = RateLimiter()
manager = ConnectionManager()


def require_auth(request: Request, authorization: str | None = Header(default=None)) -> None:
    """Require bearer auth only when API_KEY is configured; offline demos stay frictionless."""
    expected = os.getenv("API_KEY", "").strip()
    if expected and authorization != f"Bearer {expected}":
        raise HTTPException(status_code=401, detail="Valid bearer token required")
    client = request.client.host if request.client else "unknown"
    if not limiter.allow(client):
        raise HTTPException(status_code=429, detail="Rate limit exceeded; retry shortly")


@asynccontextmanager
async def lifespan(_: FastAPI):
    service.store.initialize()
    yield


app = FastAPI(
    title="RepairConnect AI 2.0 API",
    version="2.0.0",
    description="Safe, observable repair-visit operations powered by a deterministic LangGraph workflow.",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[x.strip() for x in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/", tags=["system"])
def root() -> dict[str, Any]:
    """Friendly landing response when the backend URL is opened directly."""
    return {
        "service": "RepairConnect AI 2.0 API",
        "status": "ok",
        "frontend": "http://localhost:8501",
        "docs": "http://localhost:8000/docs",
        "health": "http://localhost:8000/health",
        "message": "Open the frontend URL for the dashboard, or /docs for the API explorer.",
    }


@app.exception_handler(ValueError)
async def value_error_handler(_: Request, exc: ValueError) -> JSONResponse:
    return JSONResponse(status_code=400, content={"detail": str(exc)})


@app.get("/health", tags=["system"])
def health() -> dict[str, Any]:
    return {"status": "ok", "service": "repairconnect-api", "mode": settings.llm_mode, "database": "postgres" if service.store.postgres else "sqlite"}


@app.get("/api/v1/overview", dependencies=[Depends(require_auth)], tags=["operations"])
def overview() -> dict[str, Any]:
    snap = service.snapshot()
    calls = snap["calls"]
    outcomes = [x.get("outcome") for x in calls]
    confirmed = sum(x == "confirmed" for x in outcomes)
    escalated = sum(bool(x.get("human_handoff")) for x in snap["audit"])
    return {
        "service_day": snap["service_day"],
        "metrics": {
            "total_visits": len(snap["visits"]),
            "scheduled_visits": len(snap["schedule"]),
            "confirmation_rate": round(confirmed / len(calls) * 100, 1) if calls else 0,
            "cancellation_rate": round(outcomes.count("cancelled") / len(calls) * 100, 1) if calls else 0,
            "human_escalation_rate": round(escalated / len(calls) * 100, 1) if calls else 0,
            "waitlist_conversion": sum(x.get("status") == "assigned" for x in snap["waiting"]),
            "pending_audits": snap["pending_mongo"],
        },
        "visits": snap["visits"],
        "schedule": snap["schedule"],
        "waiting": snap["waiting"],
        "review_queue": [item for item in snap["audit"] if item.get("human_handoff")],
        "recent_calls": calls[:10],
    }


@app.post("/api/v1/calls/process", dependencies=[Depends(require_auth)], tags=["calls"])
async def process_call(payload: CallRequest) -> dict[str, Any]:
    result = service.process(payload.visit_id, payload.key, payload.reply, payload.run_id)
    await manager.broadcast({"type": "call.completed", "visit_id": payload.visit_id, "outcome": result["outcome"]})
    return result


@app.get("/api/v1/calls/{run_id}", dependencies=[Depends(require_auth)], tags=["calls"])
def get_call(run_id: str) -> dict[str, Any]:
    for item in service.snapshot()["audit"]:
        if item.get("run_id") == run_id:
            return item
    raise HTTPException(status_code=404, detail="Run not found")


@app.get("/api/v1/review-queue", dependencies=[Depends(require_auth)], tags=["operations"])
def review_queue() -> list[dict[str, Any]]:
    return [item for item in service.snapshot()["audit"] if item.get("human_handoff")]


@app.get("/api/v1/workflow/nodes", dependencies=[Depends(require_auth)], tags=["operations"])
def workflow_nodes() -> dict[str, Any]:
    return {"nodes": [
        {"id": "calling_agent", "label": "Customer calling", "kind": "agent"},
        {"id": "detail_agent", "label": "Bilingual detail extraction", "kind": "agent"},
        {"id": "rag", "label": "Grounded knowledge retrieval", "kind": "agent"},
        {"id": "decision_agent", "label": "Deterministic scheduling decision", "kind": "guardrail"},
        {"id": "human_handoff", "label": "Human escalation", "kind": "human"},
    ], "note": "Nodes are backed by the executable LangGraph in repairconnect/graph.py."}


@app.get("/api/v1/knowledge/sources", dependencies=[Depends(require_auth)], tags=["knowledge"])
def knowledge_sources() -> dict[str, Any]:
    return {"sources": ["data/faq.json"], "mode": "lexical-hybrid-local", "paid_services_required": False}


@app.post("/api/v1/knowledge/query", dependencies=[Depends(require_auth)], tags=["knowledge"])
def knowledge_query(payload: KnowledgeRequest) -> dict[str, Any]:
    return answer_question(payload.question, payload.language)


@app.get("/api/v1/evaluations/assignment", dependencies=[Depends(require_auth)], tags=["evaluation"])
def assignment_evaluation() -> dict[str, Any]:
    return {"total": len(CASES), "cases": CASES, "note": "Run through an isolated database in the Test Lab to produce fresh results."}


@app.websocket("/ws/events")
async def event_stream(socket: WebSocket) -> None:
    await manager.connect(socket)
    try:
        await socket.send_json({"type": "connected", "service": "repairconnect-api"})
        while True:
            await socket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(socket)
