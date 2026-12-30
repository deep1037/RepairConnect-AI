from datetime import datetime, timezone
from fastapi import APIRouter

from app.agents.langsmith_util import configure_langsmith_env
from app.core.config import get_settings
from app.db.mongo import check_mongo_health
from app.db.postgres import check_postgres_health
from app.rag.retriever import get_retriever

router = APIRouter(tags=["Health & Diagnostics"])


@router.get("/health")
def health():
    return {
        "status": "ok",
        "service": "RepairConnect AI 2.0",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/ready")
def ready():
    pg = check_postgres_health()
    mongo = check_mongo_health()
    settings = get_settings()
    retriever = get_retriever()
    ls = configure_langsmith_env()
    overall = "healthy" if pg["status"] == "healthy" and mongo["status"] == "healthy" else "degraded"
    return {
        "status": overall,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "services": {
            "postgresql": pg,
            "mongodb": mongo,
            "rag_engine": {
                "status": "healthy",
                "documents": len(retriever.documents),
                "chunks": len(retriever.chunks),
                "mode": "hybrid_bm25_tfidf_rrf_offline",
            },
            "llm": {
                "provider_configured": settings.LLM_PROVIDER,
                "effective_mode": settings.effective_llm_mode,
                "offline_ready": True,
            },
            "langsmith": ls,
        },
        "required_queries": {
            "postgresql_schedule_by_tech": (
                "SELECT t.tech_code, t.name AS technician, fs.scheduled_date, "
                "fs.slot_start, fs.slot_end, v.visit_code, c.name AS customer, "
                "fs.appliance_type, v.status, fs.one_line_reason "
                "FROM final_schedule fs "
                "JOIN technicians t ON t.id = fs.technician_id "
                "JOIN visits v ON v.id = fs.visit_id "
                "JOIN customers c ON c.id = fs.customer_id "
                "ORDER BY t.tech_code, fs.slot_start;"
            ),
            "mongodb_human_escalations": 'db.call_transcripts.find({ "routed_to_human": true }).sort({ "updated_at": -1 })',
        },
    }
