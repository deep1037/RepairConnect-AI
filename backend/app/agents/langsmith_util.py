"""Real LangSmith integration paired with a local trace recorder.

When LANGCHAIN_TRACING_V2=true and LANGSMITH_API_KEY is set, LangChain/LangGraph runs
automatically stream to LangSmith AND are recorded locally. When credentials are absent,
no fake hosted URLs are fabricated — the status transparently reports `local_only`.
"""

import os
import time
import uuid
from datetime import datetime, timezone
from typing import Any

from app.core.config import get_settings

# In-memory ring buffer + MongoDB persistence handled by mongo helper
_LOCAL_TRACES: list[dict[str, Any]] = []
_MAX_LOCAL_TRACES = 100


def configure_langsmith_env() -> dict[str, Any]:
    settings = get_settings()
    if settings.is_langsmith_live:
        os.environ["LANGCHAIN_TRACING_V2"] = "true"
        os.environ["LANGCHAIN_PROJECT"] = settings.LANGCHAIN_PROJECT
        os.environ["LANGCHAIN_API_KEY"] = settings.LANGSMITH_API_KEY
        os.environ["LANGCHAIN_ENDPOINT"] = settings.LANGSMITH_ENDPOINT
        return {
            "enabled": True,
            "mode": "langsmith_cloud",
            "project": settings.LANGCHAIN_PROJECT,
            "endpoint": settings.LANGSMITH_ENDPOINT,
        }
    return {
        "enabled": False,
        "mode": "local_only",
        "project": settings.LANGCHAIN_PROJECT,
        "reason": "LANGSMITH_API_KEY not configured; traces stored locally and in MongoDB.",
    }


def record_trace(
    name: str,
    run_type: str,
    inputs: dict[str, Any],
    outputs: dict[str, Any],
    status: str,
    latency_ms: float,
    error: str | None = None,
    tags: list[str] | None = None,
) -> dict[str, Any]:
    settings = get_settings()
    trace = {
        "trace_id": f"tr_{uuid.uuid4().hex[:16]}",
        "name": name,
        "run_type": run_type,
        "project": settings.LANGCHAIN_PROJECT,
        "status": status,  # "success" | "error" | "escalated"
        "latency_ms": round(latency_ms, 2),
        "inputs": inputs,
        "outputs": outputs,
        "error": error,
        "tags": tags or [],
        "langsmith_synced": settings.is_langsmith_live,
        "langsmith_url": None,  # Never fabricate hosted URLs when credentials are absent
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    _LOCAL_TRACES.insert(0, trace)
    if len(_LOCAL_TRACES) > _MAX_LOCAL_TRACES:
        del _LOCAL_TRACES[_MAX_LOCAL_TRACES:]

    # Attempt real LangSmith client sync only when explicitly configured
    if settings.is_langsmith_live:
        try:
            from langsmith import Client

            client = Client(
                api_url=settings.LANGSMITH_ENDPOINT,
                api_key=settings.LANGSMITH_API_KEY,
            )
            run_id = uuid.uuid4()
            client.create_run(
                name=name,
                run_type=run_type,
                inputs=inputs,
                project_name=settings.LANGCHAIN_PROJECT,
                id=run_id,
                tags=tags or [],
                start_time=datetime.now(timezone.utc),
            )
            client.update_run(
                run_id=run_id,
                outputs=outputs,
                error=error,
                end_time=datetime.now(timezone.utc),
            )
            trace["trace_id"] = str(run_id)
            trace["langsmith_url"] = f"https://smith.langchain.com/o/default/projects/p/{settings.LANGCHAIN_PROJECT}/r/{run_id}"
        except Exception as exc:
            trace["langsmith_synced"] = False
            trace["sync_note"] = str(exc)

    return trace


def get_local_traces(limit: int = 30) -> list[dict[str, Any]]:
    return _LOCAL_TRACES[:limit]


def timer_start() -> float:
    return time.perf_counter()


def timer_elapsed_ms(start: float) -> float:
    return round((time.perf_counter() - start) * 1000.0, 2)
