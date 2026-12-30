from datetime import datetime, timezone
from typing import Any, Optional

from pymongo import ASCENDING, DESCENDING, MongoClient
from pymongo.database import Database

from app.core.config import get_settings

_client: Optional[MongoClient] = None
_db: Optional[Database] = None


def get_mongo_client() -> MongoClient:
    global _client
    if _client is None:
        settings = get_settings()
        _client = MongoClient(settings.MONGODB_URL, serverSelectionTimeoutMS=4000)
    return _client


def get_mongo_db() -> Database:
    global _db
    if _db is None:
        settings = get_settings()
        _db = get_mongo_client()[settings.MONGODB_DB]
    return _db


def ensure_mongo_indexes() -> None:
    db = get_mongo_db()
    db.call_transcripts.create_index([("call_session_id", ASCENDING)], unique=True)
    db.call_transcripts.create_index([("routed_to_human", ASCENDING), ("updated_at", DESCENDING)])
    db.call_transcripts.create_index([("visit_code", ASCENDING)])
    db.agent_decision_logs.create_index([("call_session_id", ASCENDING), ("step_index", ASCENDING)])
    db.agent_decision_logs.create_index([("routed_to_human", ASCENDING), ("created_at", DESCENDING)])
    db.agent_decision_logs.create_index([("agent_name", ASCENDING)])
    db.evaluation_runs.create_index([("created_at", DESCENDING)])
    db.rag_documents.create_index([("doc_id", ASCENDING)], unique=True)


def check_mongo_health() -> dict[str, Any]:
    try:
        client = get_mongo_client()
        info = client.server_info()
        client.admin.command("ping")
        return {"status": "healthy", "version": info.get("version", "unknown")}
    except Exception as exc:
        return {"status": "unhealthy", "error": str(exc)}


def _serialize_doc(doc: dict[str, Any]) -> dict[str, Any]:
    out = dict(doc)
    if "_id" in out:
        out["_id"] = str(out["_id"])
    for k, v in out.items():
        if isinstance(v, datetime):
            out[k] = v.isoformat()
    return out


def upsert_call_transcript(doc: dict[str, Any]) -> dict[str, Any]:
    db = get_mongo_db()
    now = datetime.now(timezone.utc)
    payload = {**doc, "updated_at": now}
    payload.setdefault("created_at", now)
    db.call_transcripts.update_one(
        {"call_session_id": doc["call_session_id"]},
        {"$set": payload},
        upsert=True,
    )
    saved = db.call_transcripts.find_one({"call_session_id": doc["call_session_id"]})
    return _serialize_doc(saved) if saved else _serialize_doc(payload)


def append_agent_decision_log(entry: dict[str, Any]) -> dict[str, Any]:
    db = get_mongo_db()
    payload = {**entry, "created_at": datetime.now(timezone.utc)}
    res = db.agent_decision_logs.insert_one(payload)
    payload["_id"] = str(res.inserted_id)
    return _serialize_doc(payload)


def list_call_transcripts(
    limit: int = 50, routed_to_human: Optional[bool] = None
) -> list[dict[str, Any]]:
    db = get_mongo_db()
    query: dict[str, Any] = {}
    if routed_to_human is not None:
        query["routed_to_human"] = routed_to_human
    docs = db.call_transcripts.find(query).sort("updated_at", DESCENDING).limit(limit)
    return [_serialize_doc(d) for d in docs]


def get_call_transcript(call_session_id: str) -> Optional[dict[str, Any]]:
    db = get_mongo_db()
    doc = db.call_transcripts.find_one({"call_session_id": call_session_id})
    return _serialize_doc(doc) if doc else None


def list_agent_decision_logs(
    call_session_id: Optional[str] = None,
    routed_to_human: Optional[bool] = None,
    limit: int = 100,
) -> list[dict[str, Any]]:
    db = get_mongo_db()
    query: dict[str, Any] = {}
    if call_session_id:
        query["call_session_id"] = call_session_id
    if routed_to_human is not None:
        query["routed_to_human"] = routed_to_human
    docs = db.agent_decision_logs.find(query).sort("created_at", DESCENDING).limit(limit)
    return [_serialize_doc(d) for d in docs]


def save_evaluation_run(run: dict[str, Any]) -> dict[str, Any]:
    db = get_mongo_db()
    payload = {**run, "created_at": datetime.now(timezone.utc)}
    res = db.evaluation_runs.insert_one(payload)
    payload["_id"] = str(res.inserted_id)
    return _serialize_doc(payload)


def list_evaluation_runs(limit: int = 20) -> list[dict[str, Any]]:
    db = get_mongo_db()
    docs = db.evaluation_runs.find().sort("created_at", DESCENDING).limit(limit)
    return [_serialize_doc(d) for d in docs]
