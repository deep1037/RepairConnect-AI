"""Generate genuine success and fault-injection LangSmith traces with your key."""
import argparse
import os
import tempfile
import time
from pathlib import Path
from uuid import uuid4
from unittest.mock import patch
from langsmith import Client, traceable, tracing_context
from langchain_core.tracers.langchain import wait_for_all_tracers
from repairconnect.config import Settings, ROOT
from repairconnect.service import RepairService
from repairconnect.scenarios import SUCCESS

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--share",action="store_true",help="Create public share links for these MOCK traces only.")
    args=parser.parse_args()
    if not os.getenv("LANGSMITH_API_KEY"):
        raise SystemExit("Add LANGSMITH_API_KEY to your private .env, then rerun.")
    project=os.getenv("LANGSMITH_PROJECT","repairconnect-ai")
    client=Client()
    success_id,failure_id=uuid4(),uuid4()
    with tempfile.TemporaryDirectory() as tmp:
        svc=RepairService(Settings(database_url="sqlite:///"+str(Path(tmp)/"trace.db")))
        @traceable(name="Assignment success: confirmed mock visit",run_type="chain",client=client,project_name=project)
        def success():
            return svc.process(**SUCCESS)
        @traceable(name="Assignment failure: intentional waitlist fault",run_type="chain",client=client,project_name=project)
        def failure():
            with patch.object(svc.store,"fill_waiting",side_effect=RuntimeError("Intentional test: waitlist write failed")):
                return svc.process("B01","2")
        with tracing_context(enabled=True,project_name=project):
            assert success(langsmith_extra={"run_id":success_id})["outcome"]=="confirmed"
            try:
                failure(langsmith_extra={"run_id":failure_id})
            except RuntimeError:
                pass
            else:
                raise AssertionError("Fault injection did not raise")
    wait_for_all_tracers()
    client.flush()
    # Check that both real runs can actually be retrieved before presenting links.
    for attempt in range(6):
        try:
            ok=client.read_run(success_id)
            fail=client.read_run(failure_id)
            break
        except Exception:
            if attempt==5: raise
            time.sleep(2)
    if ok.error or not fail.error:
        raise RuntimeError("Unexpected trace outcomes. Inspect the runs in LangSmith.")
    lines=["# LangSmith trace links","",f"Success run ID: {success_id}",f"Failed run ID: {failure_id}",f"Project: {project}"]
    if args.share:
        lines += ["",f"Success: {client.share_run(success_id)}",f"Failure: {client.share_run(failure_id)}"]
    else:
        lines += ["","Open the named project in LangSmith to view both private runs. To share mock traces, rerun with --share."]
    path=ROOT/"docs/LANGSMITH_LINKS.md"
    path.write_text("\n".join(lines)+"\n",encoding="utf-8")
    print("\n".join(lines))

if __name__=="__main__":
    main()
