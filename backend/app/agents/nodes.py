"""All 8 specialized RepairConnect AI 2.0 LangGraph agent nodes.

1. customer_calling_agent      — IVR prompt, DTMF validation, DND gate, retry handling
2. intent_classification_agent — Bilingual intent & language classification
3. bilingual_extraction_agent  — Structured Hindi/English/Hinglish JSON extraction
4. rag_knowledge_agent         — Hybrid BM25 + TF-IDF RRF RAG with anti-hallucination guard
5. risk_assessment_agent       — Safety hazard, DND, ambiguity & escalation routing
6. technician_scheduling_agent — Deterministic transactional DB scheduling & waitlist promotion
7. human_escalation_agent      — Human review queue ticket creation & emergency instructions
8. conversation_summary_agent  — Operational summary, final TTS reply, DB & LangSmith logging
"""

import uuid
from datetime import date, datetime, timezone
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.agents.langsmith_util import record_trace, timer_elapsed_ms, timer_start
from app.agents.llm import classify_intent_offline, detect_language, extract_details_with_langchain
from app.agents.state import AgentTraceStep, RepairConnectState
from app.core.config import get_settings
from app.db.models import (
    AuditLog,
    CallResponse,
    Customer,
    HumanReviewItem,
    OutboxEvent,
    Visit,
)
from app.db.mongo import append_agent_decision_log, upsert_call_transcript
from app.rag.retriever import get_retriever
from app.scheduling.engine import (
    cancel_visit,
    confirm_visit,
    reschedule_visit_safely,
    slot_end_for,
)

IVR_PROMPT = (
    "Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule."
)


def _add_trace(
    state: RepairConnectState,
    agent_name: str,
    status: str,
    latency_ms: float,
    input_summary: str,
    output_summary: str,
    decision_reason: str,
    routed_to_human: bool = False,
) -> list[AgentTraceStep]:
    steps = list(state.get("trace_steps") or [])
    step: AgentTraceStep = {
        "step_index": len(steps) + 1,
        "agent_name": agent_name,
        "status": status,
        "latency_ms": round(latency_ms, 2),
        "input_summary": input_summary,
        "output_summary": output_summary,
        "decision_reason": decision_reason,
        "routed_to_human": routed_to_human,
    }
    steps.append(step)
    return steps


def customer_calling_agent(state: RepairConnectState) -> dict[str, Any]:
    t0 = timer_start()
    dtmf = (state.get("dtmf_key") or "").strip() or None
    msg = (state.get("user_message") or "").strip()
    retry_count = int(state.get("retry_count") or 0)
    dnd_enabled = bool(state.get("dnd_already_enabled"))

    if dnd_enabled:
        reply = "Call suppressed: this customer has opted out of future automated calls (DND enabled)."
        reason = "DND flag is active on customer profile; outbound call blocked before dialing."
        return {
            "call_status": "dnd_blocked",
            "calling_reply": reply,
            "final_reply": reply,
            "one_line_reason": reason,
            "next_route": "summary",
            "trace_steps": _add_trace(state, "customer_calling_agent", "blocked_dnd", timer_elapsed_ms(t0), "outbound_attempt", "dnd_blocked", reason),
        }

    if dtmf == "no_answer":
        reply = "Customer did not answer tomorrow's confirmation call. Logging attempt and scheduling follow-up."
        reason = "No answer received; saved response and flagged for follow-up."
        return {
            "call_status": "no_answer",
            "calling_reply": reply,
            "next_route": "intent",
            "trace_steps": _add_trace(state, "customer_calling_agent", "no_answer", timer_elapsed_ms(t0), "dtmf=no_answer", "no_answer", reason),
        }

    if dtmf == "1":
        reply = "Thank you for confirming tomorrow's visit. Please share your appliance problem, address landmark, and confirm if your slot works."
        call_status = "answered_confirm"
    elif dtmf == "2":
        reply = "Understood, you requested to cancel tomorrow's repair visit. We will release your slot immediately."
        call_status = "answered_cancel"
    elif dtmf == "3":
        reply = "Sure, let's reschedule tomorrow's visit. What single 2-hour date and time slot between 08:00 and 20:00 IST works best, and what is your address landmark?"
        call_status = "answered_reschedule"
    elif dtmf is not None and dtmf not in ("1", "2", "3"):
        call_status = "wrong_key"
        retry_count += 1
        reply = (
            f"Sorry, '{dtmf}' is not a valid option. {IVR_PROMPT}"
            if retry_count < 2
            else f"Invalid key '{dtmf}' received multiple times. Connecting you to a human coordinator."
        )
    else:
        call_status = "conversation_turn"
        reply = f"Received customer response for {state.get('visit_code') or 'visit'}."

    reason = f"Calling agent processed state '{call_status}' (dtmf={dtmf or 'none'}, msg_len={len(msg)})."
    return {
        "call_status": call_status,
        "calling_reply": reply,
        "retry_count": retry_count,
        "next_route": "intent",
        "trace_steps": _add_trace(
            state,
            "customer_calling_agent",
            "ok",
            timer_elapsed_ms(t0),
            f"dtmf={dtmf}, msg={msg[:40]}",
            call_status,
            reason,
        ),
    }


def intent_classification_agent(state: RepairConnectState) -> dict[str, Any]:
    t0 = timer_start()
    msg = state.get("user_message") or ""
    dtmf = state.get("dtmf_key")
    prev_dtmf = state.get("previous_dtmf")

    res = classify_intent_offline(msg, dtmf_key=dtmf, previous_dtmf=prev_dtmf)
    reason = res.rationale
    return {
        "intent": res.intent,
        "detected_language": res.language,
        "intent_confidence": res.confidence,
        "intent_rationale": reason,
        "trace_steps": _add_trace(
            state,
            "intent_classification_agent",
            "ok",
            timer_elapsed_ms(t0),
            f"dtmf={dtmf}, prev={prev_dtmf}, text={msg[:50]}",
            f"intent={res.intent}, lang={res.language}, conf={res.confidence}",
            reason,
        ),
    }


def bilingual_extraction_agent(state: RepairConnectState) -> dict[str, Any]:
    t0 = timer_start()
    msg = state.get("user_message") or ""
    dtmf = state.get("dtmf_key")
    prev_dtmf = state.get("previous_dtmf")

    extracted = extract_details_with_langchain(msg, dtmf_key=dtmf, previous_dtmf=prev_dtmf)
    data = extracted.model_dump()
    settings = get_settings()

    # Preserve authoritative intent from classifier when extraction didn't see free text
    if not msg and state.get("intent"):
        data["intent"] = state["intent"]

    reason = (
        f"Extracted structured JSON ({data['language']}): appliance={data.get('appliance_type') or 'n/a'}, "
        f"slot={data.get('preferred_time_slot') or 'n/a'}, ambiguous={data['is_ambiguous']}."
    )
    return {
        "extracted": data,
        "detected_language": data["language"] or state.get("detected_language", "en"),
        "llm_mode": settings.effective_llm_mode,
        "trace_steps": _add_trace(
            state,
            "bilingual_extraction_agent",
            "ok",
            timer_elapsed_ms(t0),
            f"mode={settings.effective_llm_mode}, lang={data['language']}",
            f"slot={data.get('time_slot_start')}, ambiguous={data['is_ambiguous']}, hazard={data['safety_hazard']}",
            reason,
        ),
    }


def rag_knowledge_agent(state: RepairConnectState) -> dict[str, Any]:
    t0 = timer_start()
    msg = state.get("user_message") or ""
    retriever = get_retriever()
    history_text = " ".join(
        f"{m.get('role','')}: {m.get('content','')}" for m in (state.get("conversation_history") or [])[-4:]
    )
    rag = retriever.retrieve(msg, top_k=3, conversation_context=history_text)

    if rag["unknown_price"]:
        reason = "Customer asked for an unquoted/unknown repair cost — refusing to hallucinate price and flagging human escalation."
    elif not rag["supported"]:
        reason = f"Low retrieval confidence ({rag['confidence']}); escalating unsupported question to human."
    else:
        reason = f"Grounded answer retrieved from {', '.join(rag['citations'][:2])} (confidence {rag['confidence']})."

    return {
        "rag_result": rag,
        "trace_steps": _add_trace(
            state,
            "rag_knowledge_agent",
            "ok" if rag["supported"] else "unsupported",
            timer_elapsed_ms(t0),
            f"query={msg[:50]}",
            f"supported={rag['supported']}, unknown_price={rag['unknown_price']}, conf={rag['confidence']}",
            reason,
            routed_to_human=not rag["supported"],
        ),
    }


def risk_assessment_agent(state: RepairConnectState) -> dict[str, Any]:
    t0 = timer_start()
    intent = state.get("intent", "unclear_details")
    extracted = state.get("extracted") or {}
    rag = state.get("rag_result") or {}
    retry_count = int(state.get("retry_count") or 0)

    risk_reasons: list[str] = []
    risk_level = "low"
    safety_hazard = bool(extracted.get("safety_hazard"))
    requires_human = False
    human_reason_code: Optional[str] = None
    next_route = "scheduling"

    if safety_hazard or intent == "urgent_safety":
        risk_level = "critical"
        safety_hazard = True
        requires_human = True
        human_reason_code = "burning_smell_safety"
        risk_reasons.append("Safety hazard detected (burning smell / smoke / sparks / electrical risk).")
        next_route = "escalate"
    elif intent == "dnd" or extracted.get("dnd_requested"):
        risk_level = "medium"
        risk_reasons.append("Customer opted out via Do-Not-Disturb request — suppress all future outbound calls.")
        next_route = "scheduling"
    elif intent == "no_answer":
        risk_level = "medium"
        requires_human = True
        human_reason_code = "no_answer_followup"
        risk_reasons.append("Unanswered call requires human callback or next-day retry.")
        next_route = "escalate"
    elif intent == "wrong_key":
        risk_level = "medium" if retry_count >= 2 else "low"
        if retry_count >= 2:
            requires_human = True
            human_reason_code = "wrong_key_max_retries"
            risk_reasons.append(f"Customer pressed invalid key '{state.get('dtmf_key')}' {retry_count} times.")
            next_route = "escalate"
        else:
            risk_reasons.append(f"Invalid DTMF key '{state.get('dtmf_key')}'; ask customer to press 1, 2, or 3.")
            next_route = "summary"
    elif intent == "question":
        if rag.get("unknown_price"):
            risk_level = "medium"
            requires_human = True
            human_reason_code = "unknown_price"
            risk_reasons.append("Repair cost is unknown/variable — cannot guess price; escalate to human specialist.")
            next_route = "escalate"
        elif rag and not rag.get("supported", True):
            risk_level = "medium"
            requires_human = True
            human_reason_code = "unknown_faq"
            risk_reasons.append("Unsupported FAQ question outside verified knowledge base.")
            next_route = "escalate"
        else:
            next_route = "summary"
            risk_reasons.append("Question safely answered using verified RAG citations.")
    elif extracted.get("is_ambiguous") or intent == "unclear_details":
        risk_level = "medium"
        requires_human = True
        human_reason_code = "unclear_details"
        risk_reasons.append("Ambiguous appointment details ('after lunch, maybe' etc.); human confirmation needed.")
        next_route = "escalate"
    elif intent in ("confirm", "cancel", "reschedule", "provide_details"):
        next_route = "scheduling"
        risk_reasons.append(f"Clear booking intent '{intent}' eligible for deterministic scheduling engine.")
    else:
        risk_level = "medium"
        requires_human = True
        human_reason_code = "unclear_details"
        next_route = "escalate"
        risk_reasons.append("Fallback escalation for unclassified interaction.")

    reason = " | ".join(risk_reasons)
    return {
        "risk_level": risk_level,
        "safety_hazard": safety_hazard,
        "risk_reasons": risk_reasons,
        "requires_human": requires_human,
        "human_reason_code": human_reason_code,
        "next_route": next_route,
        "trace_steps": _add_trace(
            state,
            "risk_assessment_agent",
            "escalate" if requires_human else "ok",
            timer_elapsed_ms(t0),
            f"intent={intent}, hazard={safety_hazard}, retries={retry_count}",
            f"risk={risk_level}, route={next_route}, human={requires_human}",
            reason,
            routed_to_human=requires_human,
        ),
    }


def make_scheduling_agent(db: Session):
    def technician_scheduling_agent(state: RepairConnectState) -> dict[str, Any]:
        t0 = timer_start()
        intent = state.get("intent", "")
        extracted = state.get("extracted") or {}
        visit_id = state.get("visit_id")
        customer_id = state.get("customer_id")
        lang = state.get("detected_language", "en")

        action = "none"
        result: dict[str, Any] = {"ok": True}
        reply = state.get("calling_reply") or ""
        requires_human = bool(state.get("requires_human"))
        human_reason_code = state.get("human_reason_code")
        next_route = "summary"

        # 1. DND opt-out (Case 8)
        if intent == "dnd" or extracted.get("dnd_requested"):
            action = "set_dnd"
            if customer_id:
                cust = db.get(Customer, customer_id)
                if cust:
                    cust.dnd_enabled = True
                    cust.dnd_reason = state.get("user_message") or "Requested no future contact"
                    cust.dnd_updated_at = datetime.now(timezone.utc)
                    db.add(
                        OutboxEvent(
                            event_type="customer.dnd_enabled",
                            aggregate_type="customer",
                            aggregate_id=cust.customer_code,
                            payload={"customer_code": cust.customer_code, "reason": cust.dnd_reason},
                            status="pending",
                        )
                    )
                    db.add(
                        AuditLog(
                            actor_email="scheduling-agent",
                            actor_role="agent",
                            action="CUSTOMER_DND_ENABLED",
                            resource_type="customer",
                            resource_id=cust.customer_code,
                            details={"message": cust.dnd_reason},
                        )
                    )
                    db.commit()
            if visit_id:
                visit = db.get(Visit, visit_id)
                if visit and visit.status == "pending_confirmation":
                    visit.status = "dnd_suppressed"
                    visit.confirmation_status = "dnd"
                    visit.decision_reason = "Customer opted out (DND). All future automated calls suppressed."
                    db.commit()
            reply = (
                "आपकी अनुमति का सम्मान किया गया है। हमने आपका नंबर DND सूची में जोड़ दिया है और अब आपको दोबारा कॉल नहीं किया जाएगा।"
                if lang == "hi"
                else "Understood. We have marked your profile as Do-Not-Call (DND) and will not contact you again. Your preference has been saved."
            )
            result = {"ok": True, "dnd_enabled": True, "reason": "Customer marked DND; future outbound contact suppressed."}

        # 2. Cancellation (Case 3: Press 1, then 'Actually, I will not be home', or DTMF 2)
        elif intent == "cancel":
            action = "cancel"
            if visit_id:
                result = cancel_visit(
                    db,
                    visit_id=visit_id,
                    reason_note=state.get("user_message") or "Cancelled via DTMF 2",
                    auto_promote_waitlist=True,
                )
                promoted = result.get("promoted_waitlist")
                promo_note = (
                    f" Slot re-assigned to waitlist customer {promoted['customer_name']} ({promoted['waitlist_code']})."
                    if promoted
                    else " No compatible waiting-list entry available for auto-promotion."
                )
                if lang == "hi":
                    reply = f"आपकी {result.get('freed_slot', '')} की विजिट कैंसल कर दी गई है। धन्यवाद!"
                else:
                    reply = f"Your visit for {result.get('freed_slot', '')} has been cancelled and the slot is released.{promo_note}"
                result["reason"] = result.get("reason", "Visit cancelled.") + promo_note
            else:
                reply = (
                    "Previous confirmation overridden: your visit has been cancelled and the slot would be released for waitlisted customers."
                    if state.get("previous_dtmf") == "1"
                    else "Visit cancelled in simulation and slot would be released for waitlisted customers."
                )
                result = {"ok": True, "reason": "Simulated cancellation noted (previous confirmation overridden)." if state.get("previous_dtmf") == "1" else "Simulated cancellation noted."}

        # 3. Reschedule (Case 5: Requested slot full -> preserve original!)
        elif intent == "reschedule":
            action = "reschedule"
            requested_slot = extracted.get("time_slot_start")
            if not requested_slot:
                if state.get("dtmf_key") == "3" and not (state.get("user_message") or "").strip():
                    reply = "Please tell us a single preferred 2-hour slot between 08:00 and 20:00 IST (e.g., '10:00 AM' or '4 PM')."
                    result = {"ok": True, "awaiting_slot": True, "reason": "Customer pressed 3; awaiting target slot."}
                else:
                    requires_human = True
                    human_reason_code = "unclear_details"
                    next_route = "escalate"
                    reply = "Could you please share a single date and time between 08:00 and 20:00 IST? I am also flagging this for a coordinator."
                    result = {"ok": False, "reason": "No unambiguous slot extracted for rescheduling."}
            elif visit_id:
                result = reschedule_visit_safely(
                    db,
                    visit_id=visit_id,
                    new_slot_start=requested_slot,
                    appliance_problem=extracted.get("appliance_problem"),
                    address_landmark=extracted.get("address_landmark"),
                )
                if result.get("slot_full"):
                    alts = ", ".join(f"{a['slot_start']}-{a['slot_end']} ({a['technician_name']})" for a in result.get("alternatives", []))
                    reply = (
                        f"The requested slot {result.get('requested_slot')} is already full. "
                        f"Your original appointment ({result.get('original_slot')}) has been preserved safely. "
                        f"{('Available alternatives: ' + alts + '. ') if alts else ''}"
                        "I am also routing this request to a human specialist to help confirm a new slot."
                    )
                    requires_human = True
                    human_reason_code = "slot_unavailable"
                    next_route = "escalate"
                elif result.get("ok"):
                    reply = (
                        f"Visit rescheduled to {result['new_slot']} with technician {result['technician_name']}. "
                        f"Reason: {result['reason']}"
                    )
            else:
                reply = f"Reschedule request for {requested_slot}-{slot_end_for(requested_slot)} noted."
                result = {"ok": True, "reason": f"Simulated reschedule to {requested_slot}."}

        # 4. Confirm / Provide Details
        elif intent in ("confirm", "provide_details"):
            action = "confirm"
            if visit_id:
                result = confirm_visit(
                    db,
                    visit_id=visit_id,
                    appliance_problem=extracted.get("appliance_problem"),
                    address_landmark=extracted.get("address_landmark"),
                )
                slot_str = f"{state.get('current_slot_start','')}-{state.get('current_slot_end','')}"
                if lang == "hi":
                    reply = f"आपकी कल की विजिट ({slot_str}) कन्फर्म हो गई है। कृपया अपने उपकरण की समस्या और नज़दीकी लैंडमार्क साझा करें (यदि पहले नहीं बताया है)।"
                else:
                    reply = f"Your visit for {state.get('scheduled_date','tomorrow')} at {slot_str} IST is confirmed. {('Details recorded!' if extracted.get('appliance_problem') else 'Please share your appliance problem and address landmark.')}"
            else:
                reply = "Confirmation recorded for your visit."
                result = {"ok": True, "reason": "Simulated confirmation recorded."}

        reason = result.get("reason") or f"Executed deterministic scheduling action '{action}'."
        return {
            "schedule_action": action,
            "schedule_result": result,
            "final_reply": reply,
            "one_line_reason": reason,
            "requires_human": requires_human,
            "human_reason_code": human_reason_code,
            "next_route": next_route,
            "trace_steps": _add_trace(
                state,
                "technician_scheduling_agent",
                "ok" if result.get("ok") else "conflict_preserved",
                timer_elapsed_ms(t0),
                f"action={action}, visit={state.get('visit_code')}",
                f"ok={result.get('ok')}, preserved={result.get('preserved_original', False)}",
                reason,
                routed_to_human=requires_human,
            ),
        }

    return technician_scheduling_agent


def make_human_escalation_agent(db: Session):
    def human_escalation_agent(state: RepairConnectState) -> dict[str, Any]:
        t0 = timer_start()
        reason_code = state.get("human_reason_code") or "manual_escalation"
        safety_hazard = bool(state.get("safety_hazard"))
        lang = state.get("detected_language", "en")
        visit_id = state.get("visit_id")
        customer_id = state.get("customer_id")
        rag = state.get("rag_result") or {}

        severity_map = {
            "burning_smell_safety": "critical",
            "slot_unavailable": "medium",
            "unknown_price": "medium",
            "unclear_details": "medium",
            "no_answer_followup": "low",
            "wrong_key_max_retries": "medium",
        }
        severity = severity_map.get(reason_code, "medium")

        action_map = {
            "burning_smell_safety": "IMMEDIATE callback by safety specialist; verify power/MCB is off; dispatch senior electrical technician.",
            "unknown_price": "Call customer with verified brand/part-specific price estimate (do not guess quote).",
            "unclear_details": "Confirm exact 2-hour IST window, appliance problem, and landmark before dispatching.",
            "slot_unavailable": "Offer alternative slot or manually rebalance technician schedule while preserving original booking.",
            "no_answer_followup": "Retry confirmation call in 2 hours or send SMS/WhatsApp reminder.",
            "wrong_key_max_retries": "Place manual human confirmation call.",
        }

        ticket_code = f"HRV-{uuid.uuid4().hex[:6].upper()}"
        summary_text = (
            f"[{reason_code}] {state.get('customer_name','Customer')} ({state.get('visit_code') or 'sim'}): "
            f"{(state.get('user_message') or state.get('dtmf_key') or 'No input')[:180]}"
        )
        db.add(
            HumanReviewItem(
                ticket_code=ticket_code,
                visit_id=visit_id,
                customer_id=customer_id,
                call_session_id=state.get("call_session_id"),
                reason_code=reason_code,
                severity=severity,
                summary=summary_text,
                recommended_action=action_map.get(reason_code, "Manual coordinator review."),
                status="open",
            )
        )

        if visit_id and safety_hazard:
            visit = db.get(Visit, visit_id)
            if visit:
                visit.safety_hazard = True
                visit.priority = "emergency"
                visit.status = "escalated_human"
                visit.decision_reason = f"EMERGENCY safety hazard escalated to human queue ({ticket_code})."

        db.add(
            OutboxEvent(
                event_type="human_review.created",
                aggregate_type="human_review",
                aggregate_id=ticket_code,
                payload={"ticket_code": ticket_code, "reason_code": reason_code, "severity": severity},
                status="pending",
            )
        )
        db.add(
            AuditLog(
                actor_email="human-escalation-agent",
                actor_role="agent",
                action="HUMAN_ESCALATION_CREATED",
                resource_type="human_review",
                resource_id=ticket_code,
                details={"reason_code": reason_code, "severity": severity, "safety_hazard": safety_hazard},
            )
        )
        db.commit()

        # Compose honest, safe customer-facing reply
        if reason_code == "burning_smell_safety":
            reply = (
                "सुरक्षा चेतावनी: कृपया तुरंत सुरक्षित दूरी से मुख्य स्विच/MCB बंद कर दें और उपकरण को दोबारा चालू न करें। "
                f"हमने इमरजेंसी टिकट {ticket_code} बना दिया है और हमारी सुरक्षा टीम तुरंत संपर्क करेगी।"
                if lang == "hi"
                else f"SAFETY ALERT: Please turn off the appliance at the wall switch/MCB if safe to do so, do NOT plug it back in, and do not touch damaged wiring. I have escalated this as an EMERGENCY to our human safety team (ticket {ticket_code}) for immediate priority callback."
            )
        elif reason_code == "unknown_price":
            reply = f"{rag.get('answer_draft') or 'I cannot confirm the exact repair cost without technician inspection.'} Reference ticket: {ticket_code}."
        elif reason_code == "slot_unavailable":
            reply = state.get("final_reply") or f"Requested slot is full. Your original visit is preserved and ticket {ticket_code} was created for human coordination."
        elif reason_code == "unclear_details":
            reply = f"I could not confirm an exact 2-hour slot between 08:00 and 20:00 IST from your reply. I have kept your visit pending and escalated to a coordinator ({ticket_code}) to confirm your preferred time."
        elif reason_code == "no_answer_followup":
            reply = f"Customer did not answer. Logged response and created follow-up ticket {ticket_code}."
        else:
            reply = f"Escalated to a human support specialist for accurate follow-up (ticket {ticket_code})."

        one_line = f"Escalated to human queue ({ticket_code}) due to {reason_code} [severity={severity}]."
        return {
            "requires_human": True,
            "human_ticket_code": ticket_code,
            "final_reply": reply,
            "one_line_reason": one_line,
            "trace_steps": _add_trace(
                state,
                "human_escalation_agent",
                "escalated",
                timer_elapsed_ms(t0),
                f"reason_code={reason_code}, severity={severity}",
                f"ticket={ticket_code}",
                one_line,
                routed_to_human=True,
            ),
        }

    return human_escalation_agent


def make_summary_agent(db: Session):
    def conversation_summary_agent(state: RepairConnectState) -> dict[str, Any]:
        t0 = timer_start()
        intent = state.get("intent", "unknown")
        rag = state.get("rag_result") or {}
        final_reply = state.get("final_reply") or ""

        if not final_reply:
            if intent == "question" and rag.get("supported"):
                cites = ", ".join(rag.get("citations", [])[:2])
                final_reply = f"{rag['answer_draft']} (Source: {cites})" if cites else rag["answer_draft"]
            elif intent == "wrong_key":
                final_reply = state.get("calling_reply") or f"Invalid option received. {IVR_PROMPT}"
            else:
                final_reply = state.get("calling_reply") or IVR_PROMPT

        one_line = (
            state.get("one_line_reason")
            or state.get("intent_rationale")
            or f"Processed intent '{intent}' cleanly."
        )
        requires_human = bool(state.get("requires_human"))
        total_ms = sum(s["latency_ms"] for s in (state.get("trace_steps") or []))

        summary = (
            f"Intent={intent} | Lang={state.get('detected_language','en')} | "
            f"Risk={state.get('risk_level','low')} | Human={requires_human} | {one_line}"
        )

        trace_steps = _add_trace(
            state,
            "conversation_summary_agent",
            "ok",
            timer_elapsed_ms(t0),
            f"steps={len(state.get('trace_steps') or [])}",
            f"human={requires_human}, ticket={state.get('human_ticket_code')}",
            one_line,
            routed_to_human=requires_human,
        )
        total_ms = round(sum(s["latency_ms"] for s in trace_steps), 2)

        # Save relational CallResponse in PostgreSQL
        try:
            db.add(
                CallResponse(
                    visit_id=state.get("visit_id"),
                    customer_id=state.get("customer_id"),
                    call_session_id=state.get("call_session_id", "unknown"),
                    dtmf_key=state.get("dtmf_key"),
                    response_type=intent if intent != "provide_details" else "confirmed",
                    raw_input=state.get("user_message") or state.get("dtmf_key") or "",
                    detected_language=state.get("detected_language", "en"),
                    bot_reply=final_reply,
                    routed_to_human=requires_human,
                    latency_ms=total_ms,
                )
            )
            db.commit()
        except Exception:
            db.rollback()

        # Persist rich unstructured transcript & decision logs in MongoDB
        history = list(state.get("conversation_history") or [])
        if state.get("user_message") or state.get("dtmf_key"):
            history.append(
                {
                    "role": "customer",
                    "content": state.get("user_message") or f"[DTMF: {state.get('dtmf_key')}]",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            )
        history.append(
            {
                "role": "agent",
                "content": final_reply,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        )

        try:
            upsert_call_transcript(
                {
                    "call_session_id": state.get("call_session_id", "unknown"),
                    "visit_code": state.get("visit_code"),
                    "customer_name": state.get("customer_name", "Customer"),
                    "detected_language": state.get("detected_language", "en"),
                    "intent": intent,
                    "extracted_json": state.get("extracted") or {},
                    "rag_citations": rag.get("citations", []),
                    "routed_to_human": requires_human,
                    "human_reason_code": state.get("human_reason_code"),
                    "human_ticket_code": state.get("human_ticket_code"),
                    "risk_level": state.get("risk_level", "low"),
                    "one_line_reason": one_line,
                    "summary": summary,
                    "messages": history,
                    "trace_steps": trace_steps,
                    "llm_mode": state.get("llm_mode", "offline"),
                    "total_latency_ms": total_ms,
                }
            )
            for step in trace_steps:
                append_agent_decision_log(
                    {
                        "call_session_id": state.get("call_session_id", "unknown"),
                        "visit_code": state.get("visit_code"),
                        **step,
                    }
                )
        except Exception:
            pass

        # Record local / LangSmith trace
        record_trace(
            name=f"repairconnect_call:{intent}",
            run_type="chain",
            inputs={
                "visit_code": state.get("visit_code"),
                "dtmf_key": state.get("dtmf_key"),
                "user_message": state.get("user_message"),
            },
            outputs={
                "intent": intent,
                "final_reply": final_reply,
                "routed_to_human": requires_human,
                "human_ticket_code": state.get("human_ticket_code"),
                "one_line_reason": one_line,
            },
            status="escalated" if requires_human else "success",
            latency_ms=total_ms,
            tags=["langgraph", intent, state.get("detected_language", "en")],
        )

        return {
            "final_reply": final_reply,
            "one_line_reason": one_line,
            "summary": summary,
            "conversation_history": history,
            "trace_steps": trace_steps,
            "total_latency_ms": total_ms,
        }

    return conversation_summary_agent
