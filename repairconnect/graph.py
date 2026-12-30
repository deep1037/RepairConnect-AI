"""Real LangGraph nodes, conditional edges and safe transactional decisions."""
from typing import TypedDict
from langgraph.graph import START, END, StateGraph
from repairconnect.extraction import Details, DNC, URGENT, extract, matches
from repairconnect.rag import answer_question

class CallState(TypedDict, total=False):
    run_id: str
    visit: dict
    key: str
    reply: str
    intent: str
    details: dict
    events: list[dict]
    transcript: list[dict]
    rag: dict
    outcome: str
    reason: str
    human_handoff: bool
    assigned_waiting: str | None
    selected_slot: str | None
    technician: str | None
    failure: str

MENU_EN = "Press 1 to confirm tomorrow’s visit, 2 to cancel, 3 to reschedule."
MENU_HI = "कल की विजिट की पुष्टि के लिए 1, रद्द करने के लिए 2, समय बदलने के लिए 3 दबाएँ।"
FOLLOW_EN = "Please share the appliance problem, address landmark and preferred time slot (9 AM, 11 AM, 2 PM, 4 PM)."
FOLLOW_HI = "उपकरण की समस्या, पते का लैंडमार्क और पसंदीदा समय (सुबह 9, 11, दोपहर 2, शाम 4 बजे) बताइए।"

def event(state, node, message):
    return state.get("events",[]) + [{"node":node,"message":message}]

def build_graph(store, db, settings):
    def calling(state):
        v = state["visit"]
        key, reply = state["key"].strip(), state["reply"]
        language = v["language"]
        tr = []
        if v["do_not_call"]:
            intent = "suppressed"
        elif v["status"] == "cancelled":
            intent = "closed"
        else:
            tr = [{"role":"agent","text":MENU_HI if language=="hi" else MENU_EN},
                  {"role":"customer","text":key or "[no answer]"}]
            if key in ("1","3"):
                tr.append({"role":"agent","text":FOLLOW_HI if language=="hi" else FOLLOW_EN})
            if reply:
                tr.append({"role":"customer","text":reply})
            if matches(DNC, key+" "+reply): intent = "do_not_call"
            elif matches(URGENT, key+" "+reply): intent = "urgent"
            elif not key or key.lower() in ("no answer","no_answer"): intent = "no_answer"
            elif key=="1": intent = "confirm"
            elif key=="2": intent = "cancel"
            elif key=="3": intent = "reschedule"
            else: intent = "invalid_key"
        return {"intent":intent,"transcript":tr,"events":event(state,"calling_agent",f"Recorded {intent}.")}

    def detail(state):
        try:
            d = extract(state["reply"],state["visit"]["language"],settings.llm_mode,settings.model)
            return {"details":d.model_dump(),"events":event(state,"detail_agent","Validated structured JSON.")}
        except Exception as exc:
            # No credentials or raw provider error are written to logs.
            return {"details":Details(language=state["visit"]["language"]).model_dump(),
                    "failure":type(exc).__name__,
                    "events":event(state,"detail_agent","Extraction failed; routing safely to human.")}

    def rag(state):
        d = state["details"]
        answer = answer_question(d["question"],d["language"])
        return {"rag":answer,"events":event(state,"rag",answer["source"] or "No supported FAQ match."),
                "transcript":state["transcript"]+[{"role":"agent","text":answer["answer"]}]}

    def decision(state):
        v, intent, vid = state["visit"],state["intent"],state["visit"]["id"]
        day, old_slot, old_tech = v["service_day"],v["slot"],v["technician_id"]
        d = state.get("details",{})
        result = {"human_handoff":False,"assigned_waiting":None,"selected_slot":old_slot,"technician":old_tech}
        def result_for(outcome, reason, *, human=False, status=None):
            if status:
                store.set_status(db,vid,status,reason)
            result.update(outcome=outcome,reason=reason,human_handoff=human)
            return result
        def cancel():
            store.execute(db,"DELETE FROM schedule WHERE visit_id=?",(vid,))
            result.update(selected_slot=None,technician=None,
                          assigned_waiting=store.fill_waiting(db,day,old_slot,old_tech))
            return result_for("cancelled","Customer cancelled; freed slot offered to matching FIFO waitlist.",status="cancelled")
        if intent == "suppressed":
            r = result_for("suppressed","Do-not-call preference blocks further automated contact.")
        elif intent == "closed":
            r = result_for("closed","Visit is already cancelled; no contact initiated.")
        elif intent == "do_not_call" or d.get("intent") == "do_not_call":
            store.execute(db,"UPDATE customers SET do_not_call=1 WHERE id=?",(v["customer_id"],))
            r = result_for("do_not_call","Contact opt-out saved; booking unchanged pending manual review.",human=True)
        elif intent == "urgent" or d.get("urgent"):
            r = result_for("urgent_handoff","Potential safety concern; stop routine scheduling and alert human.",human=True,status="human_review")
        elif intent == "cancel" or d.get("intent") == "cancel":
            r = cancel()
        elif intent == "invalid_key":
            r = result_for("invalid_key","Invalid key logged; ask for 1, 2 or 3. Reservation retained.")
        elif intent == "no_answer":
            r = result_for("no_answer","No answer logged; keep unconfirmed reservation for review/retry.")
        elif state.get("failure"):
            r = result_for("human_review","Structured extraction failed; manual follow-up required.",human=True,status="human_review")
        else:
            store.save_details(db,vid,d)
            if state.get("rag") and not state["rag"]["known"]:
                r = result_for("unknown_faq","Question not supported by FAQ; no price invented.",human=True,status="human_review")
            elif d.get("intent") == "unclear" or not all(d.get(k) for k in ("problem","landmark","preferred_slot")):
                r = result_for("unclear_details","Missing or vague problem, landmark or exact time; request human clarification.",human=True,status="human_review")
            else:
                requested = d["preferred_slot"]
                if requested == old_slot:
                    r = result_for("confirmed","Details complete; existing technician slot confirmed.",status="confirmed")
                else:
                    new_tech = store.get_free(db,day,requested)
                    if not new_tech:
                        r = result_for("slot_full","Requested slot is full; keep original reservation, ask human for alternatives.",human=True,status="human_review")
                    else:
                        # The previous reservation is released only after availability is established;
                        # transaction + unique constraints guarantee no double-booking.
                        store.execute(db,"DELETE FROM schedule WHERE visit_id=?",(vid,))
                        store.execute(db,"INSERT INTO schedule VALUES (?,?,?,?)",(new_tech,day,requested,vid))
                        result.update(selected_slot=requested,technician=new_tech,
                                      assigned_waiting=store.fill_waiting(db,day,old_slot,old_tech))
                        r = result_for("rescheduled","Requested slot reserved; former slot offered to matching FIFO waitlist.",status="confirmed")
        messages = {
            "confirmed":("Your visit is confirmed.","आपकी विजिट की पुष्टि हो गई है।"),
            "rescheduled":("Your visit has been rescheduled.","आपकी विजिट का समय बदल गया है।"),
            "cancelled":("Your visit is cancelled.","आपकी विजिट रद्द हो गई है।"),
            "invalid_key":("Please press 1, 2 or 3.","कृपया 1, 2 या 3 दबाएँ।"),
            "do_not_call":("We will not call you again.","हम आपको दोबारा कॉल नहीं करेंगे।"),
            "urgent_handoff":("Stop using the appliance if safe. I will escalate this to a human.","यदि सुरक्षित हो तो उपकरण का उपयोग रोकें। मैं मानव एजेंट को सूचित करूँगा।"),
        }
        tr = state["transcript"][:]
        if r["outcome"] not in ("no_answer","suppressed","closed"):
            default = ("A human agent will follow up.","मानव एजेंट आगे संपर्क करेगा।")
            tr.append({"role":"agent","text":messages.get(r["outcome"],default)[v["language"]=="hi"]})
        return {**r,"transcript":tr,"events":event(state,"decision_agent",r["reason"])}

    def handoff(state):
        return {"events":event(state,"human_handoff","Queued for human review; no invented decision.")}
    def after_call(state):
        return "detail_agent" if state["intent"] in ("confirm","reschedule","urgent") else "decision_agent"
    def after_detail(state):
        d=state.get("details",{})
        return "rag" if d.get("question") and not d.get("urgent") and d.get("intent") not in ("cancel","do_not_call") else "decision_agent"
    builder = StateGraph(CallState)
    for name, fn in (("calling_agent",calling),("detail_agent",detail),("rag",rag),("decision_agent",decision),("human_handoff",handoff)):
        builder.add_node(name,fn)
    builder.add_edge(START,"calling_agent")
    builder.add_conditional_edges("calling_agent",after_call,{"detail_agent":"detail_agent","decision_agent":"decision_agent"})
    builder.add_conditional_edges("detail_agent",after_detail,{"rag":"rag","decision_agent":"decision_agent"})
    builder.add_edge("rag","decision_agent")
    builder.add_conditional_edges("decision_agent",lambda s: "human_handoff" if s["human_handoff"] else END,
                                  {"human_handoff":"human_handoff",END:END})
    builder.add_edge("human_handoff",END)
    return builder.compile()
