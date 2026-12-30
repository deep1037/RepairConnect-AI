"""Streamlit control room. All data and calls are fictional simulations."""
import json
import tempfile
from pathlib import Path

import streamlit as st
from repairconnect.config import Settings
from repairconnect.service import RepairService
from repairconnect.scenarios import CASES, SUCCESS

st.set_page_config(page_title="RepairConnect | Operations", page_icon="🛠️", layout="wide")
st.markdown("""
<style>
.block-container {max-width: 1300px; padding-top: 2.1rem; padding-bottom:3rem;}
[data-testid="stSidebar"] {border-right:1px solid #dbe2e8;}
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] h2 {font-size:1.35rem;}
[data-testid="stMetric"] {background:white;border:1px solid #dfe6eb;border-radius:14px;padding:16px 18px;box-shadow:0 2px 6px #14243308;}
[data-testid="stMetricLabel"] {color:#567080;}
[data-testid="stMetricValue"] {font-size:2rem;font-weight:650;letter-spacing:-.04em;}
[data-testid="stVerticalBlockBorderWrapper"] {border-color:#dce4ea;background:#fff;border-radius:14px;}
h1,h2,h3 {letter-spacing:-.035em;}
.stButton button[kind="primary"] {background:#157B72;border:0;color:white;font-weight:650;}
</style>
""",unsafe_allow_html=True)

@st.cache_resource
def get_service(settings):
    return RepairService(settings)

settings=Settings.from_env()
try:
    service=get_service(settings)
    snap=service.snapshot()
except Exception as exc:
    st.error(f"Database unavailable ({type(exc).__name__}). Check .env or start Docker services. See README.")
    st.stop()

with st.sidebar:
    st.subheader("RepairConnect")
    st.caption("AI SERVICE OPERATIONS")
    view=st.radio("Workspace", ["Call simulator","Technician schedule","Human review","Audit records","Test lab"], label_visibility="collapsed")
    st.divider()
    st.caption("Environment")
    st.write("🟢 LangGraph active")
    st.write("Model: **"+("Live LLM" if settings.llm_mode=="live" else "Offline extraction")+"**")
    st.write("SQL: **"+("PostgreSQL" if service.store.postgres else "SQLite demo")+"**")
    st.write("Audit: **"+("MongoDB configured" if settings.mongo_uri else "Local outbox")+"**")
    st.caption("Mock data only. No real phone calls.")
    if settings.mongo_uri and st.button("Retry audit delivery"):
        st.info(service.store.sync_mongo())

st.title(view)
st.caption(f"Service day: {snap['service_day']}  ·  3 technicians  ·  10 original bookings  ·  4 waiting-list customers")
metrics=st.columns(4)
metrics[0].metric("Reserved slots",f"{len(snap['schedule'])} / 12")
metrics[1].metric("Confirmed visits",sum(v["status"]=="confirmed" for v in snap["visits"]))
metrics[2].metric("Waiting customers",sum(w["status"]=="waiting" for w in snap["waiting"]))
metrics[3].metric("Review events",sum(a.get("human_handoff",False) for a in snap["audit"]))

def frame(rows, keys=None):
    if rows:
        st.dataframe([{k:r.get(k) for k in keys} for r in rows] if keys else rows,hide_index=True,width="stretch")
    else:
        st.info("No records yet.")

if view=="Call simulator":
    presets={"Successful confirmation":SUCCESS, **{c["title"]:c for c in CASES}}
    def load_preset():
        p=presets[st.session_state.preset]
        st.session_state.visit_choice=p["visit_id"]
        st.session_state.call_key=p["key"]
        st.session_state.call_reply=p["reply"]
    if "visit_choice" not in st.session_state:
        st.session_state.preset="Successful confirmation"
        load_preset()
    left,right=st.columns([1,1.1],gap="large")
    with left:
        with st.container(border=True):
            st.subheader("Simulate a call")
            st.selectbox("Scenario",list(presets),key="preset",on_change=load_preset)
            visit_labels={v["id"]:f"{v['id']} · {v['name']} · {v['appliance']}" for v in snap["visits"]}
            st.selectbox("Booking",list(visit_labels),format_func=visit_labels.get,key="visit_choice")
            st.text_input("Key pressed (blank = no answer)",key="call_key",max_chars=100)
            st.text_area("Customer reply (Hindi / English)",key="call_reply",height=120,max_chars=2000)
            st.caption("Example: Fridge not cooling; landmark: City Library; slot 4 PM")
            if st.button("Run agent workflow",type="primary",width="stretch"):
                with st.spinner("Running graph and saving response…"):
                    try:
                        st.session_state.last_result=service.process(st.session_state.visit_choice,st.session_state.call_key,st.session_state.call_reply)
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Call failed and transaction rolled back ({type(exc).__name__}).")
    with right:
        with st.container(border=True):
            st.subheader("Agent execution")
            r=st.session_state.get("last_result")
            if not r:
                st.caption("Workflow is ready. Run a scenario to inspect the agent responses.")
                st.markdown("**Calling agent** — classify response and record it")
                st.markdown("**Detail agent** — structured Hindi / English input")
                st.markdown("**Decision agent** — confirm, move, cancel or hand off")
                st.markdown("**Human handoff** — uncertain or urgent requests")
            else:
                label=r["outcome"].replace("_"," ").title()
                if r["human_handoff"]:
                    st.warning(label+" — "+r["reason"])
                elif r["outcome"] in ("confirmed","rescheduled","cancelled"):
                    st.success(label+" — "+r["reason"])
                else:
                    st.info(label+" — "+r["reason"])
                if r.get("assigned_waiting"):
                    st.success("Waiting-list booking assigned: "+r["assigned_waiting"])
                for e in r["events"]:
                    st.markdown("**"+e["node"].replace("_"," ").title()+"**")
                    st.caption(e["message"])
                st.caption(r["audit_delivery"])
                if r.get("details"):
                    with st.expander("Extracted JSON",expanded=True):
                        st.json(r["details"])
                if r.get("rag"):
                    st.markdown("**FAQ answer**")
                    st.write(r["rag"]["answer"])
                    st.caption("Source: "+(r["rag"]["source"] or "No matching FAQ"))
                with st.expander("Call transcript"):
                    for turn in r["transcript"]:
                        st.markdown("**"+turn["role"].title()+"**")
                        st.write(turn["text"])
elif view=="Technician schedule":
    st.subheader("Daily reservations")
    cols=st.columns(3)
    for column,tech in zip(cols,["T01","T02","T03"]):
        with column:
            with st.container(border=True):
                rows=[r for r in snap["schedule"] if r["technician_id"]==tech]
                st.subheader((rows[0]["technician"] if rows else tech)+" · "+tech)
                for slot in ["09:00","11:00","14:00","16:00"]:
                    r=next((r for r in rows if r["slot"]==slot),None)
                    st.markdown("**"+slot+"**")
                    if r:
                        st.write(r["customer"]+" · "+r["appliance"])
                        st.caption(r["visit_id"]+"  |  "+r["status"].replace("_"," ").title())
                    else:
                        st.success("Available")
                    if slot!="16:00":
                        st.divider()
    st.subheader("Schedule query result")
    frame(snap["schedule"],["technician","slot","visit_id","customer","appliance","status"])
    st.subheader("Waiting list (FIFO for matching time)")
    frame(snap["waiting"],["id","name","appliance","preferred_slot","status","assigned_visit"])
elif view=="Human review":
    st.subheader("Escalated call events")
    cases=[a for a in snap["audit"] if a.get("human_handoff")]
    frame(cases,["received_at","visit_id","outcome","reason"])
    if cases:
        choice=st.selectbox("Inspect case",range(len(cases)),format_func=lambda i:cases[i]["visit_id"]+" · "+cases[i]["outcome"])
        st.json(cases[choice])
    st.subheader("Contact opt-outs")
    frame([v for v in snap["visits"] if v["do_not_call"]],["id","name","status","reason"])
    if settings.mongo_uri and st.button("Query MongoDB handoffs"):
        try:
            st.json(service.store.mongo_handoffs())
        except Exception as exc:
            st.error(f"MongoDB query failed ({type(exc).__name__})")
elif view=="Audit records":
    st.subheader("SQL call responses")
    frame(snap["calls"],["visit_id","raw_key","raw_details","outcome","reason","received_at"])
    if settings.mongo_uri:
        st.caption(f"MongoDB outbox pending: {snap['pending_mongo']}")
    else:
        st.caption("Local outbox is the demo audit store; configure MongoDB to deliver documents.")
    st.subheader("Saved agent document")
    if snap["audit"]:
        idx=st.selectbox("Run",range(len(snap["audit"])),format_func=lambda i:snap["audit"][i]["visit_id"]+" · "+snap["audit"][i]["outcome"])
        st.json(snap["audit"][idx])
        st.download_button("Export JSON",json.dumps(snap["audit"][idx],ensure_ascii=False,indent=2),"agent_run.json","application/json")
    else:
        st.info("Run a simulated call to create a document.")
elif view=="Test lab":
    st.subheader("Assignment validation")
    st.caption("Runs all eight assignment scenarios in a fresh isolated SQLite database; existing bookings remain unchanged.")
    if st.button("Run all 8 test cases",type="primary"):
        with tempfile.TemporaryDirectory() as tmp:
            test_service=RepairService(Settings(database_url="sqlite:///"+str(Path(tmp)/"test.db")))
            results=[]
            for c in CASES:
                r=test_service.process(c["visit_id"],c["key"],c["reply"])
                results.append({"case":c["title"],"expected":c["expected"],"actual":r["outcome"],
                                "result":"PASS" if c["expected"]==r["outcome"] else "FAIL","reason":r["reason"]})
            st.session_state.test_results=results
    if "test_results" in st.session_state:
        results=st.session_state.test_results
        passed=sum(r["result"]=="PASS" for r in results)
        (st.success if passed==8 else st.error)(f"{passed}/8 assignment scenarios passed")
        frame(results)
    else:
        frame([{"case":c["title"],"expected":c["expected"]} for c in CASES])
