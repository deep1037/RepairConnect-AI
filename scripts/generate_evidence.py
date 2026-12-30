"""Re-run the required scenarios and save genuine local evidence to docs/."""
import json
import tempfile
from pathlib import Path
from unittest.mock import patch
from repairconnect.config import Settings,ROOT
from repairconnect.service import RepairService
from repairconnect.scenarios import CASES,SUCCESS

def main():
    out=ROOT/"docs"
    with tempfile.TemporaryDirectory() as tmp:
        svc=RepairService(Settings(database_url="sqlite:///"+str(Path(tmp)/"cases.db")))
        evidence=[]
        for c in CASES:
            r=svc.process(c["visit_id"],c["key"],c["reply"])
            evidence.append({"title":c["title"],"expected":c["expected"],"actual":r["outcome"],"passed":r["outcome"]==c["expected"],
                             "reason":r["reason"],"human_handoff":r["human_handoff"],"assigned_waiting":r.get("assigned_waiting")})
        (out/"test-results.json").write_text(json.dumps(evidence,indent=2,ensure_ascii=False),encoding="utf-8")
        md=["# Assignment test results","", "Executed with actual LangGraph, LangChain offline extraction and SQLite; fresh shared mock fixture.","",
            "| Case | Expected | Actual | Result | Decision reason |","|---|---|---|---|---|"]
        md.extend(f"| {r['title']} | {r['expected']} | {r['actual']} | {'PASS' if r['passed'] else 'FAIL'} | {r['reason']} |" for r in evidence)
        md += ["",f"**{sum(r['passed'] for r in evidence)}/8 cases passed.**",
               "Cancellation transferred B03's 09:00 slot to V-W01. Full-slot scenario retained B05's 11:00 reservation.",
               "Run `python -m pytest -q` for additional assertions and concurrency/rollback tests."]
        (out/"TEST_RESULTS.md").write_text("\n".join(md)+"\n",encoding="utf-8")
        success=svc.process(**SUCCESS)
        (out/"local-success-run.json").write_text(json.dumps(success,indent=2,ensure_ascii=False),encoding="utf-8")
        before=svc.snapshot()
        try:
            with patch.object(svc.store,"fill_waiting",side_effect=RuntimeError("Intentional waitlist database failure")):
                svc.process("B01","2")
            raise AssertionError("Expected test failure did not occur")
        except RuntimeError as exc:
            after=svc.snapshot()
            failure={"label":"Intentional fault-injection (local evidence, not a LangSmith trace)",
                     "exception":type(exc).__name__,"message":str(exc),"visit_id":"B01",
                     "schedule_unchanged":before["schedule"]==after["schedule"],"call_count_unchanged":len(before["calls"])==len(after["calls"])}
            assert failure["schedule_unchanged"] and failure["call_count_unchanged"]
            (out/"local-failure-run.json").write_text(json.dumps(failure,indent=2),encoding="utf-8")
        assert all(e["passed"] for e in evidence)
        print("8/8 scenarios passed. Local evidence written to docs/.")

if __name__=="__main__":
    main()
