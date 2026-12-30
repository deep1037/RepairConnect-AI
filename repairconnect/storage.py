"""SQL scheduling and transactional audit outbox; Mongo is the document sink."""
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from repairconnect.config import ROOT, Settings

SLOTS = ("09:00", "11:00", "14:00", "16:00")


class Storage:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.postgres = settings.database_url.startswith(("postgresql://", "postgres://"))
        if not self.postgres and not settings.database_url.startswith("sqlite:///"):
            raise ValueError("DATABASE_URL must be postgresql:// or sqlite:///")

    def connect(self):
        if self.postgres:
            import psycopg
            from psycopg.rows import dict_row
            return psycopg.connect(self.settings.database_url, row_factory=dict_row, connect_timeout=5)
        path = Path(self.settings.database_url.removeprefix("sqlite:///"))
        if not path.is_absolute():
            path = ROOT / path
        path.parent.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(path, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        db.execute("PRAGMA busy_timeout = 10000")
        return db

    def execute(self, db, sql, args=()):
        return db.execute(sql.replace("?", "%s") if self.postgres else sql, args)

    def rows(self, db, sql, args=()):
        return [dict(row) for row in self.execute(db, sql, args).fetchall()]

    @contextmanager
    def transaction(self, write=False):
        db = self.connect()
        try:
            if write:
                if self.postgres:
                    # Serialize scheduling and idempotency checks across worker processes.
                    db.execute("SELECT pg_advisory_xact_lock(732210)")
                else:
                    db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    def initialize(self):
        with self.transaction(write=True) as db:
            for stmt in (ROOT / "data/schema.sql").read_text(encoding="utf-8").split(";"):
                if stmt.strip():
                    self.execute(db, stmt)
            if self.rows(db, "SELECT value FROM metadata WHERE name='service_day'"):
                return
            day = (datetime.now(ZoneInfo("Asia/Kolkata")).date() + timedelta(days=1)).isoformat()
            seed = json.loads((ROOT / "data/seed.json").read_text(encoding="utf-8"))
            self.execute(db, "INSERT INTO metadata VALUES ('service_day',?)", (day,))
            for tech in seed["technicians"]:
                self.execute(db, "INSERT INTO technicians VALUES (?,?)", (tech["id"], tech["name"]))
            for vid, name, lang, appliance, tech, slot in seed["bookings"]:
                self.execute(db, "INSERT INTO customers(id,name,language) VALUES (?,?,?)", (vid,name,lang))
                self.execute(db, """INSERT INTO visits(id,customer_id,appliance,service_day,status,reason)
                             VALUES (?,?,?,?,'pending','Awaiting confirmation')""", (vid,vid,appliance,day))
                self.execute(db, "INSERT INTO schedule VALUES (?,?,?,?)", (tech,day,slot,vid))
            for i, (wid, name, lang, appliance, slot) in enumerate(seed["waiting"], 1):
                self.execute(db, "INSERT INTO customers(id,name,language) VALUES (?,?,?)", (wid,name,lang))
                self.execute(db, """INSERT INTO waiting_list(id,customer_id,appliance,service_day,preferred_slot,priority,status)
                             VALUES (?,?,?,?,?,?,'waiting')""", (wid,wid,appliance,day,slot,i))

    def visit(self, db, visit_id):
        data = self.rows(db, """SELECT v.*,c.name,c.language,c.do_not_call,s.technician_id,s.slot
                 FROM visits v JOIN customers c ON c.id=v.customer_id
                 LEFT JOIN schedule s ON s.visit_id=v.id WHERE v.id=?""", (visit_id,))
        if not data:
            raise ValueError("Unknown visit ID")
        return data[0]

    def set_status(self, db, visit_id, status, reason):
        self.execute(db, "UPDATE visits SET status=?,reason=? WHERE id=?", (status,reason,visit_id))

    def save_details(self, db, visit_id, details):
        # Incomplete later turns must not overwrite previously collected facts.
        self.execute(db, """UPDATE visits SET problem=COALESCE(?,problem), landmark=COALESCE(?,landmark),
                     preferred_slot=COALESCE(?,preferred_slot) WHERE id=?""",
                     (details.get("problem"),details.get("landmark"),details.get("preferred_slot"),visit_id))

    def get_free(self, db, day, slot):
        free = self.rows(db, """SELECT t.id FROM technicians t
                    WHERE NOT EXISTS (SELECT 1 FROM schedule s WHERE s.technician_id=t.id
                    AND s.service_day=? AND s.slot=?) ORDER BY t.id""", (day,slot))
        return free[0]["id"] if free else None

    def fill_waiting(self, db, day, slot, technician_id):
        if not slot or not technician_id:
            return None
        rows = self.rows(db, """SELECT w.* FROM waiting_list w JOIN customers c ON c.id=w.customer_id
                     WHERE w.status='waiting' AND w.service_day=? AND w.preferred_slot=?
                     AND c.do_not_call=0 ORDER BY w.priority,w.id LIMIT 1""", (day,slot))
        if not rows:
            return None
        w = rows[0]
        visit_id = "V-" + w["id"]
        self.execute(db, """INSERT INTO visits(id,customer_id,appliance,service_day,status,preferred_slot,reason)
                     VALUES (?,?,?,?,'waitlist_assigned',?,'FIFO matching waiting-list slot; pre-authorized mock preference')""",
                     (visit_id,w["customer_id"],w["appliance"],day,slot))
        self.execute(db, "INSERT INTO schedule VALUES (?,?,?,?)", (technician_id,day,slot,visit_id))
        self.execute(db, "UPDATE waiting_list SET status='assigned',assigned_visit=? WHERE id=?", (visit_id,w["id"]))
        return visit_id

    def snapshot(self):
        with self.transaction() as db:
            day = self.rows(db, "SELECT value FROM metadata WHERE name='service_day'")[0]["value"]
            return {
                "service_day": day,
                "visits": self.rows(db, """SELECT v.id,c.name,c.language,v.appliance,v.status,v.reason,c.do_not_call,
                            s.slot,s.technician_id FROM visits v JOIN customers c ON c.id=v.customer_id
                            LEFT JOIN schedule s ON s.visit_id=v.id ORDER BY v.id"""),
                "schedule": self.rows(db, """SELECT t.name technician,s.technician_id,s.slot,s.visit_id,c.name customer,
                            v.appliance,v.status,s.service_day FROM schedule s JOIN technicians t ON t.id=s.technician_id
                            JOIN visits v ON v.id=s.visit_id JOIN customers c ON c.id=v.customer_id
                            WHERE s.service_day=? ORDER BY s.technician_id,s.slot""",(day,)),
                "waiting": self.rows(db, """SELECT w.id,c.name,w.appliance,w.preferred_slot,w.priority,w.status,w.assigned_visit
                            FROM waiting_list w JOIN customers c ON c.id=w.customer_id ORDER BY w.priority"""),
                "calls": self.rows(db, "SELECT * FROM call_responses ORDER BY received_at DESC"),
                "audit": [json.loads(r["payload"]) for r in self.rows(db,"SELECT payload FROM audit_outbox")],
                "pending_mongo": self.rows(db,"SELECT COUNT(*) AS count FROM audit_outbox WHERE delivered=0")[0]["count"],
            }

    def sync_mongo(self):
        """Idempotent delivery (Mongo unique _id). Keep the outbox on any error."""
        if not self.settings.mongo_uri:
            return "local audit outbox (MongoDB not configured)"
        from pymongo import MongoClient
        try:
            with MongoClient(self.settings.mongo_uri, serverSelectionTimeoutMS=2500, connectTimeoutMS=2500) as client:
                collection = client[self.settings.mongo_database]["agent_runs"]
                collection.create_index("human_handoff")
                with self.transaction() as db:
                    pending = self.rows(db, "SELECT run_id,payload FROM audit_outbox WHERE delivered=0")
                for row in pending:
                    doc = json.loads(row["payload"])
                    collection.replace_one({"_id": row["run_id"]}, {"_id":row["run_id"], **doc}, upsert=True)
                    with self.transaction(write=True) as db:
                        self.execute(db,"UPDATE audit_outbox SET delivered=1 WHERE run_id=?",(row["run_id"],))
                return "MongoDB synced"
        except Exception as exc:
            return f"MongoDB unavailable ({type(exc).__name__}); audit safely queued"

    def mongo_handoffs(self):
        from pymongo import MongoClient
        if not self.settings.mongo_uri:
            raise ValueError("Configure MONGODB_URI first")
        with MongoClient(self.settings.mongo_uri, serverSelectionTimeoutMS=2500) as client:
            return list(client[self.settings.mongo_database].agent_runs.find({"human_handoff": True}))
