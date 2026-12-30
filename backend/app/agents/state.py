from typing import Any, Optional, TypedDict
from pydantic import BaseModel, Field


class ExtractedDetails(BaseModel):
    language: str = Field(default="en", description="Detected language: en | hi | hinglish")
    appliance_type: Optional[str] = None
    appliance_brand: Optional[str] = None
    appliance_problem: Optional[str] = None
    address_landmark: Optional[str] = None
    preferred_time_slot: Optional[str] = None
    time_slot_start: Optional[str] = None
    time_slot_end: Optional[str] = None
    is_ambiguous: bool = False
    ambiguity_reasons: list[str] = Field(default_factory=list)
    urgency_level: str = Field(default="normal", description="normal | high | emergency")
    safety_hazard: bool = False
    dnd_requested: bool = False
    intent: str = Field(default="unclear_details")
    confidence: float = Field(default=0.75, ge=0.0, le=1.0)


class IntentResult(BaseModel):
    intent: str
    language: str
    confidence: float
    rationale: str


class AgentTraceStep(TypedDict):
    step_index: int
    agent_name: str
    status: str
    latency_ms: float
    input_summary: str
    output_summary: str
    decision_reason: str
    routed_to_human: bool


class RepairConnectState(TypedDict, total=False):
    # Input context
    call_session_id: str
    visit_id: Optional[int]
    visit_code: Optional[str]
    customer_id: Optional[int]
    customer_name: str
    customer_zone: str
    customer_language: str
    scheduled_date: str
    current_slot_start: str
    current_slot_end: str
    appliance_type: str
    previous_dtmf: Optional[str]
    dtmf_key: Optional[str]
    user_message: str
    conversation_history: list[dict[str, str]]
    retry_count: int
    dnd_already_enabled: bool

    # Agent outputs
    call_status: str
    calling_reply: str
    detected_language: str
    intent: str
    intent_confidence: float
    intent_rationale: str
    extracted: dict[str, Any]
    rag_result: dict[str, Any]
    risk_level: str
    safety_hazard: bool
    risk_reasons: list[str]
    requires_human: bool
    human_reason_code: Optional[str]
    human_ticket_code: Optional[str]
    schedule_action: str
    schedule_result: dict[str, Any]
    final_reply: str
    one_line_reason: str
    summary: str
    next_route: str
    error: Optional[str]

    # Observability
    trace_steps: list[AgentTraceStep]
    llm_mode: str
    total_latency_ms: float
