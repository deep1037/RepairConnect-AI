"""Orchestration boundary: atomic SQL transaction, graph execution, audit delivery."""
import json
from uuid import uuid4
from datetime import datetime, timezone
from repairconnect.config import Settings
from repairconnect.storage import Storage
from repairconnect.graph import build_graph

class RepairService:
    def __init__(self, settings=None):
        self.settings = settings or Settings.from_env()
        self.store = Storage(self.settings)
        self.store.initialize()

    def process(self, visit_id, key, reply="", run_id=None):
        run_id = run_id or str(uuid4())
        key, reply = str(key).strip()[:100], str(reply).strip()[:2000]
        with self.store.transaction(write=True) as db:
            prior = self.store.rows(db,"SELECT payload FROM audit_outbox WHERE run_id=?",(run_id,))
            if prior:
                doc = json.loads(prior[0]["payload"])
                if (doc["visit_id"],doc["key"],doc["reply"]) != (visit_id,key,reply):
                    raise ValueError("Idempotency key reused with different data")
            else:
                visit = self.store.visit(db,visit_id)
                now = datetime.now(timezone.utc).isoformat()
                graph = build_graph(self.store,db,self.settings)
                state = graph.invoke({"run_id":run_id,"visit":visit,"key":key,"reply":reply,"events":[],"transcript":[]},
                                     config={"run_name":"repairconnect_visit","metadata":{"run_id":run_id,"visit_id":visit_id}})
                doc = {k:val for k,val in state.items() if k != "visit"}
                doc.update(visit_id=visit_id,received_at=now,mode=self.settings.llm_mode)
                self.store.execute(db,"INSERT INTO call_responses VALUES (?,?,?,?,?,?,?,?)",
                                   (run_id,visit_id,now,key,reply,state["intent"],state["outcome"],state["reason"]))
                self.store.execute(db,"INSERT INTO audit_outbox(run_id,payload) VALUES (?,?)",
                                   (run_id,json.dumps(doc,ensure_ascii=False)))
        return {**doc,"audit_delivery":self.store.sync_mongo()}

    def snapshot(self):
        return self.store.snapshot()
