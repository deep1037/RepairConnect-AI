from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.agents.langsmith_util import configure_langsmith_env, get_local_traces
from app.db.mongo import list_evaluation_runs
from app.db.postgres import get_db
from app.evaluation.runner import load_jsonl_examples, run_full_evaluation
from app.rag.retriever import get_retriever
from app.schemas.api import RagIngestRequest, RagSearchRequest

kb_router = APIRouter(prefix="/knowledge", tags=["RAG Knowledge Base"])
eval_router = APIRouter(prefix="/evaluation", tags=["AI Evaluation & LangSmith"])


@kb_router.get("/documents")
def list_documents():
    retriever = get_retriever()
    return {
        "documents": [
            {k: v for k, v in d.items() if k != "content"} for d in retriever.documents
        ],
        "total_chunks": len(retriever.chunks),
        "retrieval_mode": "hybrid_bm25_tfidf_rrf_offline",
    }


@kb_router.post("/search")
def search_knowledge(payload: RagSearchRequest):
    retriever = get_retriever()
    return retriever.retrieve(
        payload.query,
        top_k=payload.top_k,
        conversation_context=payload.conversation_context,
    )


@kb_router.post("/documents", status_code=201)
def ingest_document(payload: RagIngestRequest):
    retriever = get_retriever()
    doc = retriever.ingest_document(
        doc_id=payload.doc_id,
        title=payload.title,
        content=payload.content,
        category=payload.category,
    )
    return {"ingested": True, "document": doc, "total_chunks": len(retriever.chunks)}


@kb_router.delete("/documents/{doc_id}")
def delete_document(doc_id: str):
    retriever = get_retriever()
    ok = retriever.delete_document(doc_id)
    if not ok:
        raise HTTPException(
            status_code=400,
            detail="Document not found or built-in corpus documents cannot be deleted.",
        )
    return {"deleted": True, "doc_id": doc_id}


@eval_router.post("/run")
def execute_evaluation(db: Session = Depends(get_db)):
    return run_full_evaluation(db, persist=True)


@eval_router.get("/history")
def evaluation_history():
    try:
        runs = list_evaluation_runs(limit=15)
    except Exception:
        runs = []
    return {"items": runs}


@eval_router.get("/jsonl")
def get_jsonl_dataset():
    return load_jsonl_examples()


@eval_router.get("/traces")
def get_traces():
    return {
        "langsmith": configure_langsmith_env(),
        "traces": get_local_traces(limit=40),
    }
