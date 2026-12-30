"""Run against the configured, dedicated MOCK PostgreSQL and MongoDB databases."""
import json
from repairconnect.config import Settings
from repairconnect.service import RepairService

def main():
    settings=Settings.from_env()
    if not settings.database_url.startswith(("postgresql://","postgres://")) or not settings.mongo_uri:
        raise SystemExit("Configure both DATABASE_URL (PostgreSQL) and MONGODB_URI first.")
    svc=RepairService(settings)
    # Opt for the wrong-key scenario to avoid changing any existing reservations.
    result=svc.process("B01","7")
    print("SQL response:",result["outcome"])
    print("Audit delivery:",result["audit_delivery"])
    if result["audit_delivery"]!="MongoDB synced":
        raise SystemExit("MongoDB sync failed; inspect the outbox and connection.")
    from pymongo import MongoClient
    with MongoClient(settings.mongo_uri,serverSelectionTimeoutMS=5000) as client:
        doc=client[settings.mongo_database].agent_runs.find_one({"_id":result["run_id"]})
        assert doc and doc["outcome"]==result["outcome"]
        print(json.dumps(doc,indent=2,ensure_ascii=False))
        print("Human handoff records:",client[settings.mongo_database].agent_runs.count_documents({"human_handoff":True}))
    print("PostgreSQL and MongoDB round-trip PASS.")

if __name__=="__main__":
    main()
