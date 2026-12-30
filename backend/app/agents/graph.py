"""Real LangGraph StateGraph wiring all 8 RepairConnect AI 2.0 agents together.

Graph topology:
  START -> customer_calling_agent
           ├─(dnd_blocked)────────────────────> conversation_summary_agent -> END
           └─(intent)─> intent_classification_agent
                        └─> bilingual_extraction_agent
                            ├─(question)─> rag_knowledge_agent ─> risk_assessment_agent
                            └─(other)──────────────────────────> risk_assessment_agent
                                                                  ├─(escalate)───> human_escalation_agent ─> conversation_summary_agent -> END
                                                                  ├─(scheduling)─> technician_scheduling_agent
                                                                  │                 ├─(escalate)─> human_escalation_agent ─> conversation_summary_agent -> END
                                                                  │                 └─(summary)──> conversation_summary_agent -> END
                                                                  └─(summary)────> conversation_summary_agent -> END
"""

from typing import Any, Optional

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from sqlalchemy.orm import Session

from app.agents.langsmith_util import configure_langsmith_env
from app.agents.nodes import (
    bilingual_extraction_agent,
    customer_calling_agent,
    intent_classification_agent,
    make_human_escalation_agent,
    make_scheduling_agent,
    make_summary_agent,
    rag_knowledge_agent,
    risk_assessment_agent,
)
from app.agents.state import RepairConnectState

_checkpointer = MemorySaver()


def _route_after_calling(state: RepairConnectState) -> str:
    return "summary" if state.get("next_route") == "summary" else "intent"


def _route_after_extraction(state: RepairConnectState) -> str:
    if state.get("intent") == "question":
        return "rag"
    return "risk"


def _route_after_risk(state: RepairConnectState) -> str:
    route = state.get("next_route", "summary")
    if route == "escalate":
        return "escalate"
    if route == "scheduling":
        return "scheduling"
    return "summary"


def _route_after_scheduling(state: RepairConnectState) -> str:
    return "escalate" if state.get("next_route") == "escalate" else "summary"


def build_repairconnect_graph(db: Session):
    configure_langsmith_env()

    builder = StateGraph(RepairConnectState)
    builder.add_node("customer_calling_agent", customer_calling_agent)
    builder.add_node("intent_classification_agent", intent_classification_agent)
    builder.add_node("bilingual_extraction_agent", bilingual_extraction_agent)
    builder.add_node("rag_knowledge_agent", rag_knowledge_agent)
    builder.add_node("risk_assessment_agent", risk_assessment_agent)
    builder.add_node("technician_scheduling_agent", make_scheduling_agent(db))
    builder.add_node("human_escalation_agent", make_human_escalation_agent(db))
    builder.add_node("conversation_summary_agent", make_summary_agent(db))

    builder.add_edge(START, "customer_calling_agent")
    builder.add_conditional_edges(
        "customer_calling_agent",
        _route_after_calling,
        {"intent": "intent_classification_agent", "summary": "conversation_summary_agent"},
    )
    builder.add_edge("intent_classification_agent", "bilingual_extraction_agent")
    builder.add_conditional_edges(
        "bilingual_extraction_agent",
        _route_after_extraction,
        {"rag": "rag_knowledge_agent", "risk": "risk_assessment_agent"},
    )
    builder.add_edge("rag_knowledge_agent", "risk_assessment_agent")
    builder.add_conditional_edges(
        "risk_assessment_agent",
        _route_after_risk,
        {
            "escalate": "human_escalation_agent",
            "scheduling": "technician_scheduling_agent",
            "summary": "conversation_summary_agent",
        },
    )
    builder.add_conditional_edges(
        "technician_scheduling_agent",
        _route_after_scheduling,
        {"escalate": "human_escalation_agent", "summary": "conversation_summary_agent"},
    )
    builder.add_edge("human_escalation_agent", "conversation_summary_agent")
    builder.add_edge("conversation_summary_agent", END)

    return builder.compile(checkpointer=_checkpointer)


def run_call_workflow(
    db: Session,
    initial_state: RepairConnectState,
    thread_id: Optional[str] = None,
) -> dict[str, Any]:
    graph = build_repairconnect_graph(db)
    config = {"configurable": {"thread_id": thread_id or initial_state["call_session_id"]}}
    return dict(graph.invoke(initial_state, config=config))


GRAPH_TOPOLOGY = {
    "nodes": [
        {"id": "customer_calling_agent", "label": "Customer Calling Agent", "role": "IVR menu, DTMF validation, DND gate", "group": "intake"},
        {"id": "intent_classification_agent", "label": "Intent Classifier", "role": "EN/HI/Hinglish intent detection & reversal handling", "group": "nlp"},
        {"id": "bilingual_extraction_agent", "label": "Bilingual Extractor", "role": "LangChain structured JSON extraction", "group": "nlp"},
        {"id": "rag_knowledge_agent", "label": "RAG Knowledge Agent", "role": "Hybrid BM25 + TF-IDF RRF search & citations", "group": "knowledge"},
        {"id": "risk_assessment_agent", "label": "Risk Assessment Agent", "role": "Safety hazards, DND, ambiguity & escalation routing", "group": "safety"},
        {"id": "technician_scheduling_agent", "label": "Technician Scheduler", "role": "Deterministic transactional booking & waitlist", "group": "action"},
        {"id": "human_escalation_agent", "label": "Human Escalation Agent", "role": "Priority review queue & emergency guidance", "group": "action"},
        {"id": "conversation_summary_agent", "label": "Conversation Summary", "role": "Summary, TTS reply, MongoDB & LangSmith traces", "group": "output"},
    ],
    "edges": [
        {"from": "customer_calling_agent", "to": "intent_classification_agent", "condition": "call answered / turn"},
        {"from": "customer_calling_agent", "to": "conversation_summary_agent", "condition": "DND blocked"},
        {"from": "intent_classification_agent", "to": "bilingual_extraction_agent", "condition": "always"},
        {"from": "bilingual_extraction_agent", "to": "rag_knowledge_agent", "condition": "intent == question"},
        {"from": "bilingual_extraction_agent", "to": "risk_assessment_agent", "condition": "other intents"},
        {"from": "rag_knowledge_agent", "to": "risk_assessment_agent", "condition": "always"},
        {"from": "risk_assessment_agent", "to": "human_escalation_agent", "condition": "safety / unknown / unclear / no_answer"},
        {"from": "risk_assessment_agent", "to": "technician_scheduling_agent", "condition": "confirm / cancel / reschedule / dnd"},
        {"from": "risk_assessment_agent", "to": "conversation_summary_agent", "condition": "answered FAQ / retry prompt"},
        {"from": "technician_scheduling_agent", "to": "human_escalation_agent", "condition": "requested slot full"},
        {"from": "technician_scheduling_agent", "to": "conversation_summary_agent", "condition": "action completed"},
        {"from": "human_escalation_agent", "to": "conversation_summary_agent", "condition": "always"},
    ],
}
